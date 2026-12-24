"""S2b: el archivo de la pantalla de Viajes (site/vista_viajes.js)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parent.parent / "site"


def test_archivo_nuevo_servido_y_en_el_index(web_ctx):
    from web import sitio
    assert sitio.ESTATICOS_SITE["vista_viajes.js"] == "text/javascript"
    html = (SITE / "index.html").read_text(encoding="utf-8")
    assert html.index("vista_viajes.js") < html.index('src="vistas.js"') and 'id="vista-viaje"' in html
    assert web_ctx.cliente().get("/vista_viajes.js").status_code == 200


def test_textos_de_viajes_en_los_dos_idiomas():
    import yaml
    es, en = (yaml.safe_load((SITE.parent / "i18n" / f"{x}.yaml").read_text(encoding="utf-8")) for x in ("es", "en"))
    claves = {k for k in es if k.startswith("sitio.sencillo.")}
    assert claves and claves == {k for k in en if k.startswith("sitio.sencillo.")}
    codigo = (SITE / "vista_viajes.js").read_text(encoding="utf-8")
    import re
    assert set(re.findall(r'T\("(sitio\.sencillo\.[\w]+)"', codigo)) <= claves


@pytest.mark.skipif(not shutil.which("node"), reason="sin node")
def _optimistic_helpers():
    """The real in-flight message helpers of vista_chat.js (the small chat sends through them)."""
    src = (SITE / "vista_chat.js").read_text(encoding="utf-8")
    return src[src.index("let chatPendienteSeq"):src.index("/** The loading placeholder")]


STUBS_CHAT_EN_CAMINO = """
const h = () => ({}), chatHora = () => "", chatFecha = () => new Date(), vibrarApp = () => {};
const stubNodo = () => ({ classList: { add() {} }, dataset: {}, setAttribute() {}, querySelector: () => ({ append() {} }) });
"""


def test_chat_chiquito_conserva_lo_escrito_y_el_foco_al_repintar():
    src = (SITE / "vista_viajes.js").read_text(encoding="utf-8")
    i = src.index("const borradoresChico")
    fn = src[i:src.index("\n}\n", src.index("function sencilloChatChico(")) + 3]
    js = """
const T = (k) => k, grupoCache = { lista: [] }, chatPonerGlobitos = () => {}, chatPost = async () => ({ id: 1, texto: "x" });
const chatChicoNuevos = () => "", chatTextoError = () => "", sencilloMensajeChico = (m) => m, selectorActualizar = () => {};
const nuevaCaja = () => { const c = new EventTarget(); c.value = ""; return c; };
const DS = { burbujaChat: () => stubNodo(), chatChico: (o) => { const campo = nuevaCaja(), n = { dataset: {}, isConnected: true, poner() {}, resumir() {}, caja: { querySelector: () => campo, foco: () => { n.foco = true; } } };
  n.opts = o; n.campo = campo; return n; } };
""" + STUBS_CHAT_EN_CAMINO + _optimistic_helpers() + fn + """
const a = sencilloChatChico(3);
a.campo.value = "hola que"; a.campo.dispatchEvent(new Event("input")); a.campo.dispatchEvent(new Event("focusin"));
a.isConnected = false;   // el repintado quita el nodo viejo
const b = sencilloChatChico(3), otro = sencilloChatChico(4);
setTimeout(() => {
  const antes = [b.campo.value, b.foco === true, otro.campo.value, !otro.foco];
  b.opts.caja.onEnviar("hola").then(() => { const c = sencilloChatChico(3); console.log(JSON.stringify([...antes, c.campo.value])); });
}, 5);
"""
    assert json.loads(subprocess.run(["node"], input=js, capture_output=True, text=True, check=True).stdout) == ["hola que", True, "", True, ""]


@pytest.mark.skipif(not shutil.which("node"), reason="sin node")
def test_chat_chiquito_se_expande_en_su_sitio_y_recuerda_el_estado():
    src = (SITE / "vista_viajes.js").read_text(encoding="utf-8")
    i = src.index("const borradoresChico")
    fn = src[i:src.index("\n}\n", src.index("function sencilloChatChico(")) + 3]
    js = """
const T = (k) => k, chatPonerGlobitos = () => {}, chatPost = async () => ({ id: 99, texto: "nuevo" });
const chatChicoNuevos = () => "", chatTextoError = () => "", sencilloMensajeChico = (m) => Object.assign(new String(m.texto), { classList: { add() {} } }), selectorActualizar = () => {};
const grupoCache = { lista: [{ id: 3, chat: { ultimos: Array.from({ length: 20 }, (_, i) => ({ texto: "m" + (i + 10) })), sin_leer: 0 } }] };
let pedidos = [];
const grupoGet = async (url) => { pedidos.push(url); return { mensajes: Array.from({ length: 30 }, (_, i) => ({ texto: "m" + i })) }; };
const nuevaCaja = () => { const c = new EventTarget(); c.value = ""; return c; };
const DS = { burbujaChat: () => stubNodo(), chatChico: (o) => { const campo = nuevaCaja(), n = { dataset: {}, isConnected: true, vistos: null, ocupadoVeces: 0,
  poner(m) { if (m !== undefined) n.vistos = m; }, resumir() {}, ocupado(si) { if (si) n.ocupadoVeces++; }, caja: { querySelector: () => campo, foco() {} } };
  n.opts = o; n.campo = campo; return n; } };
""" + STUBS_CHAT_EN_CAMINO + _optimistic_helpers() + fn + """
(async () => {
  const a = sencilloChatChico(3);
  const antes = [a.opts.expandido, a.vistos];
  a.opts.alExpandir(true);
  await new Promise((r) => setTimeout(r, 5));
  const abierto = [a.vistos.length, a.vistos[0], a.vistos[19], a.ocupadoVeces, pedidos];
  const b = sencilloChatChico(3);   // repintado: sigue expandido
  await b.opts.caja.onEnviar("hola");
  const enviado = [b.opts.expandido, b.vistos.length, b.vistos[19]];
  b.opts.alExpandir(false);
  const c = sencilloChatChico(3);
  console.log(JSON.stringify([antes, abierto, [b.opts.expandido], enviado, c.opts.expandido]));
})();
"""
    r = json.loads(subprocess.run(["node"], input=js, capture_output=True, text=True, check=True).stdout)
    assert r[0] == [False, None]
    assert r[1] == [20, "m10", "m29", 0, []]   # los 20 ya venían en /api/grupos: expandir no pide nada
    assert r[2] == [True] and r[3] == [True, 20, "nuevo"] and r[4] is False


def test_mapita_del_grupo_en_viajes_va_sin_monitos():
    assert "monitos: false" in (SITE / "vista_viajes.js").read_text(encoding="utf-8")
    assert 'v.monitos === false' in (SITE / "viaje_hoy.js").read_text(encoding="utf-8")
    assert 'v.monitos === false' in (SITE / "app.js").read_text(encoding="utf-8")


def test_la_cosa_ganada_tambien_cae_en_la_tarjeta_de_grupo_de_viajes():
    hoy = (SITE / "viaje_hoy.js").read_text(encoding="utf-8")
    assert "const hayPaso = !!v.paso" in hoy and 'sitio.viaje.cosa_ganaste' in hoy and 'sitio.viaje.cosa_en' in hoy
    assert "globito(repite, colapsa)" in hoy and "DS.globoUno(g, alCerrar)" in hoy   # se queda crecida hasta cerrar el globito
    assert "data-yo" in (SITE / "corredor.js").read_text(encoding="utf-8")


@pytest.mark.skipif(not shutil.which("node"), reason="sin node")
def test_aplica_cosa_decide_primera_vez_y_repeticion():
    fuente = (SITE / "viaje_hoy.js").read_text(encoding="utf-8")
    js = fuente.split("function aplicaCosa")[1].split("/** Pinta la tarjeta")[0]
    js = "function aplicaCosa" + js + """
const lug = [{ nombre: "A", km: 0 }, { nombre: "B", km: 10 }, { nombre: "C", km: 20 }];
const p = { cosa: "gorra", dato: "x", lugar: "B" };
console.log(JSON.stringify([aplicaCosa(p, lug, 5, 12, true, false), aplicaCosa(p, lug, 5, 12, false, false),
  aplicaCosa(p, lug, 5, 12, false, true), aplicaCosa(p, lug, 10, 15, false, true), aplicaCosa(p, lug, 0, 10, false, true),
  aplicaCosa({ cosa: "c", dato: "d", titulo: "t" }, lug, 5, 12, false, true), aplicaCosa({ ...p, lugar: "Z" }, lug, 5, 12, false, true), aplicaCosa(null, lug, 0, 1, true, false)]));
"""
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    assert json.loads(r.stdout) == [True, False, True, False, True, True, False, False]


def test_arrived_card_offers_choose_next_trip_as_the_main_action_and_the_no_route_group_says_when_km_count():
    """W: after arriving, «Elegir siguiente viaje» sits under the card (personal always; a group only for who may choose: `puede_elegir`).
    X: a group with no route says the trip starts with what each one did this week."""
    js = (SITE / "vista_viajes.js").read_text()
    assert 'hoy && hoy.estado === "llego" && puede' in js and 'siguiente(`#juntos/${id}/viaje`)' in js
    assert 'const llegado = (ui().viaje || {}).estado === "llego"' in js and "t && llegado" in js
    es = (SITE.parent / "i18n" / "es.yaml").read_text()
    assert 'sitio.viaje.elegir_siguiente: "Elegir siguiente viaje"' in es
    assert "Al elegir una ruta, el viaje arranca con lo que cada quien ya lleva esta semana" in es


def test_passport_and_map_counters_say_what_they_count():
    """Y: «Ver los N sellos por ganar», «Encontraste N de M cosas escondidas en el mapa» (the bare numbers had no meaning)."""
    es = (SITE.parent / "i18n" / "es.yaml").read_text()
    en = (SITE.parent / "i18n" / "en.yaml").read_text()
    assert 'sitio.viaje.pas_ver_todos: "Ver los {n} sellos por ganar ›"' in es and "stamps still to win" in en
    assert "cosas escondidas en el mapa" in es and "things hidden on the map" in en


def test_help_page_starts_with_trips_and_walks_then_training_under_its_own_heading():
    """Z: «Viajes y caminatas» first (5 plain cards, es/en), the training blocks below under «Entrenamiento»."""
    js = (SITE / "vistas.js").read_text()
    final = js[js.index('$("vista-ayuda").replaceChildren'):]
    assert final.index('T("sitio.ay.via_t")') < final.index("...viajes") < final.index("...entreno")
    assert 'h("h3", { class: "titular ancha" }, T("sitio.ay.entreno_t"))' in js
    for lang in ("es", "en"):
        catalog = json.loads((SITE / "i18n" / f"{lang}.json").read_text())
        for n in range(1, 6):
            assert catalog[f"sitio.ay.v{n}_t"] and catalog[f"sitio.ay.v{n}_x"]
        assert catalog["sitio.ay.via_t"] and catalog["sitio.ay.entreno_t"]


def test_runner_rows_show_the_average_pace_and_the_week_before_the_plan_says_what_it_is_for():
    """AB: the run row says its pace (min/km or min/mi by units) without opening the day; «Antes del plan» has a one-line note;
    the first card of a new trip says «Cuenta desde hoy»."""
    semanas = (SITE / "vista_semanas.js").read_text()
    assert "conRitmo ? `${mmss(U.pace(detalle.ritmo_s))} ${U.paceLabel()}` : null" in semanas
    assert 's.antes_plan ? h("p", { class: "nota" }, T("sitio.sel.antes_x")) : null' in semanas
    app = (SITE / "app.js").read_text()
    assert 'v.desde_hoy && !llego ? T("sitio.viaje.cuenta_hoy") : ""' in app
