"""Lo que pinta Hoy con ui.primer_inicio (node, DOM mínimo): vistas, barras, saltar, el 5 de 5 y la única invitación (los cinco sellos del pasaporte)."""
import json
import shutil

import pytest

from test_sitio_arte import SITE, _node

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="sin node")

IDS = ["cuenta", "garmin", "plan", "grupo", "inbody"]


def barras(vista, hechos, siguiente=None, lista=()):
    return {"llave": 7, "vista": vista, "hechos": len(hechos), "siguiente": siguiente, "lista": list(lista), "liga": "/liga", "ocultar": "/ocultar",
            "pasos": [{"id": p, "hecho": p in hechos, "url": f"/{p}", "saltar": f"salta_{p}"} for p in IDS]}


def correr(js, *, guardado=None, quieto=False, sin_almacen=False, ok=True):
    """Corre `js` con botonRegistrar(), invitaciones() y sus ayudas; `guardado` = lo que el teléfono recuerda."""
    src = (SITE / "app.js").read_text(encoding="utf-8")
    fuente = src[src.index("function barrasVistas("):src.index("function recordatorioCorrida(")]
    stubs = """
const guardado = %s, posts = [], timers = []; let recargas = 0, PI = null;
globalThis.localStorage = { getItem: (k) => { if (%s) throw new Error("no"); return guardado[k] ?? null; }, setItem: (k, v) => { if (%s) throw new Error("no"); guardado[k] = v; } };
globalThis.window = { matchMedia: true }; globalThis.matchMedia = () => ({ matches: %s });
globalThis.fetch = async (url, o) => { posts.push([url, Object.fromEntries(o.body)]); return { ok: %s, url }; };
globalThis.setTimeout = (f, ms) => timers.push([f, ms]);
const avisos = []; avisarAccion = (texto, malo) => avisos.push([texto, !!malo]);
const $ = () => ({ dataset: { csrf: "c" } }); const ui = () => ({ primer_inicio: PI, app: globalThis.EN_APP }); const recargarDatos = async () => { recargas++; };
Nodo.prototype.addEventListener = function (e, f) { (this.al = this.al || {})[e] = f; };
Nodo.prototype.remove = function () { this.quitado = true; };
const texto = (n) => n.texto !== undefined ? n.texto : (n.hijos || []).map(texto).join(" ");
const clases = (n) => todos(n).map((x) => (x.attrs || {}).class || "").filter(Boolean);
const botones = (n) => todos(n).filter((x) => ["a", "button"].includes(x.tag));
const sellos = (n) => { const svg = todos(n).find((x) => x.tag === "svg" && x.attrs.class === "pi-sellos"); return svg.hijos.map((slot) => todos(slot).map((x) => (x.attrs || {}).class || "").filter(Boolean)); };
""" % (json.dumps(guardado or {}), json.dumps(sin_almacen), json.dumps(sin_almacen), json.dumps(quieto), json.dumps(ok))
    return _node(stubs + fuente + 'tarjetaNotificaciones = () => h("div", { class: "notif" }, "notif");\n' + js)


def pintar(b, **kw):
    return correr("""
PI = { registrar: "/actividad/nueva", barras: %s };
const pasos = tarjetaPrimerosPasos(), out = [pasos, botonRegistrar()].filter(Boolean), c = pasos;
let visto = null;
if (c) { c.alVerse(); visto = { ...guardado }; }
console.log(JSON.stringify({ n: out.length, una: c && c.attrs["data-una-vez"], texto: c && texto(c), clases: c && clases(c), sellos: c && sellos(c),
  botones: c && botones(c).map((x) => [texto(x), x.attrs.href || null]), visto, guardado, esperas: timers.map((t) => t[1]), ultimo: texto(out[out.length - 1]) }));
""" % json.dumps(b), **kw)


def test_grande_sin_garmin():
    r = pintar(barras("garmin", ["cuenta"], "garmin", ["plan", "grupo", "inbody"]))
    assert r["n"] == 2 and r["ultimo"] == "sitio.pi.registrar" and r["una"] == "pasos-7-garmin-1"
    assert "card pi-tarjeta pi-grande" in r["clases"] and "pi-msg" in r["clases"]
    assert r["botones"][:3] == [["sitio.pi.conectar", "/garmin"], ["sitio.pi.liga", None], ["sitio.pi.sin_garmin", None]]
    assert [b[1] for b in r["botones"][3:]] == ["/plan", "/grupo", "/inbody"]
    assert r["sellos"][0] == ["ps", "ps-hueco", "ps a-sella a-d1"]    # primera vez: el sello entintado se estampa
    assert r["sellos"][1] == ["ps", "ps-hueco", "ps-sigue a-asoma"]   # el que sigue se asoma
    assert r["sellos"][2:] == [["ps", "ps-hueco"]] * 3                # el resto, solo su hueco punteado
    assert r["visto"] == {"pasos-7": "1"}


def _reloj(app, puente):
    b = barras("reloj", ["cuenta"], "reloj", ["plan", "grupo", "inbody"])
    b["pasos"][1] = {"id": "reloj", "hecho": False, "url": None, "saltar": "paso_reloj"}
    return pintar(b) if False else correr("""
PI = { registrar: "/actividad/nueva", barras: %s }; globalThis.EN_APP = %s; window.AhiApp = %s; let abierto = 0;
if (%s) window.AhiApp.conectarReloj = () => { abierto++; };
const c = tarjetaPrimerosPasos(); const bs = botones(c);
if (bs.length && bs[0].al && bs[0].al.click) bs[0].al.click();
console.log(JSON.stringify({ texto: texto(c), botones: bs.map((x) => [texto(x), x.attrs.href || null]), abierto }));
""" % (json.dumps(b), json.dumps(app), "{}", json.dumps(puente)))


def test_reloj_dentro_de_la_app_abre_la_pantalla_nativa():
    r = _reloj(True, True)
    assert "sitio.pi.reloj_t" in r["texto"] and "sitio.pi.reloj_x" in r["texto"]
    assert r["botones"][:2] == [["sitio.pi.reloj_b", None], ["sitio.pi.reloj_no", None]] and r["abierto"] == 1
    assert all(b[1] != "/garmin" for b in r["botones"])


def test_reloj_fuera_de_la_app_solo_dice_que_la_descargues():
    web = _reloj(False, False)
    assert "sitio.pi.reloj_web_t" in web["texto"] and "sitio.pi.reloj_web" in web["texto"] and web["abierto"] == 0
    assert "sitio.pi.reloj_t " not in web["texto"] + " "   # nothing can be connected on the web: the title says to download the app
    assert [b[0] for b in web["botones"]][0] == "sitio.pi.reloj_sin"   # the web asks «¿Tienes un reloj?»; «No tengo reloj» answers no (marks the step done)
    vieja = _reloj(True, False)   # inside the app but without the bridge (older app, iOS for now)
    assert "sitio.pi.reloj_vieja" in vieja["texto"] and vieja["botones"][0][0] == "sitio.pi.reloj_no"


def test_historial_se_arma_sin_boton_ni_saltar():
    r = pintar(barras("historial", ["cuenta", "garmin"], None, ["grupo", "inbody"]))
    assert "card pi-tarjeta pi-grande pi-espera" in r["clases"] and r["clases"].count("ps ps-arma") == 5
    assert [b[1] for b in r["botones"]] == ["/grupo", "/inbody"] and "sitio.pi.mientras" in r["texto"]
    assert r["visto"] == {"pasos-7": "0"}   # las barras no dicen cuántas van: al llegar el historial se encienden
    assert pintar(barras("historial", ["cuenta", "garmin"]), guardado={"pasos-7": "1"})["visto"] == {"pasos-7": "1"}


def test_compacta_enciende_solo_la_barra_nueva():
    b = barras("compacta", ["cuenta", "garmin", "grupo"], "plan")
    r = pintar(b, guardado={"pasos-7": "2"})
    assert "card pi-tarjeta pi-compacta" in r["clases"] and "sitio.pi.compacta" in r["texto"]
    assert r["botones"] == [["sitio.pi.paso_plan", "/plan"], ["sitio.pi.saltar", None]]
    assert r["sellos"] == [["ps", "ps-hueco", "ps"], ["ps", "ps-hueco", "ps"], ["ps", "ps-hueco", "ps a-sella a-d3"],
                           ["ps", "ps-hueco", "ps-sigue a-asoma"], ["ps", "ps-hueco"]]
    assert r["visto"] == {"pasos-7": "3"}
    assert not any("a-sella" in c for c in pintar(b, guardado={"pasos-7": "3"})["clases"])


def test_cinco_de_cinco_solo_si_aqui_se_vio_incompleta():
    b = barras("completa", IDS)
    r = pintar(b, guardado={"pasos-7": "4"})
    assert r["n"] == 2 and r["clases"].count("ps a-brinca") == 5 and "sitio.pi.n_de" in r["texto"]
    assert r["botones"] == [] and r["visto"] == {"pasos-7": "5"} and r["esperas"] == [2200]
    for guardado in ({}, {"pasos-7": "5"}, {"pasos-8": "2"}):   # nunca la vio, ya la despidió, u otra cuenta
        r = pintar(b, guardado=guardado)
        assert r["n"] == 1 and r["guardado"] == guardado
    quieto = pintar(b, guardado={"pasos-7": "4"}, quieto=True)
    assert quieto["n"] == 1 and quieto["guardado"] == {"pasos-7": "5"}


def test_sin_almacenamiento_no_rompe():
    assert pintar(barras("compacta", ["cuenta", "garmin"], "plan"), sin_almacen=True)["n"] == 2
    assert pintar(barras("completa", IDS), sin_almacen=True)["n"] == 1


@pytest.mark.parametrize("ok,recargas", [(True, 1), (False, 0)])
def test_saltar_manda_el_aviso_y_vuelve_a_pedir_los_datos(ok, recargas):
    r = correr("""
PI = { barras: %s };
const c = tarjetaPrimerosPasos(), b = botones(c).find((x) => texto(x) === "sitio.pi.saltar");
(async () => { await b.al.click(); console.log(JSON.stringify({ posts, recargas, disabled: b.disabled })); })();
""" % json.dumps(barras("compacta", ["cuenta", "garmin"], "plan")), ok=ok)
    assert r["posts"] == [["/ocultar", {"csrf": "c", "id": "salta_plan", "huella": "0"}]]
    assert r["recargas"] == recargas and r["disabled"] is False


def test_coach_ve_la_lista_sin_barras_y_sin_clave_no_hay_nada():
    r = correr("""
const pintado = () => [tarjetaPrimerosPasos(), botonRegistrar()].filter(Boolean);
PI = { registrar: "/a/3/actividad/nueva", pasos: [{ id: "plan", url: "/a/3/plan/nuevo" }] };
const coach = pintado();
PI = { registrar: null, pasos: [] }; const solo = pintado().length;
PI = undefined;
console.log(JSON.stringify({ clases: coach.flatMap(clases), texto: coach.map(texto), solo, sin: pintado().length }));
""")
    assert not any(c.startswith("pi-tarjeta") or "pi-sellos" in c for c in r["clases"]) and "pi-paso" in r["clases"]
    assert "sitio.pi.pasos_t" in r["texto"][0] and r["solo"] == 0 and r["sin"] == 0


def test_la_barra_se_marca_vista_solo_a_la_vista():
    r = _node("""
const n = new Nodo("div"); n.setAttribute("data-una-vez", "pasos"); n.escondido = true; let veces = 0; n.alVerse = () => veces++; enPagina = [n];
const pasos = []; DS.animar.unaVez(); pasos.push(veces); n.escondido = false; DS.animar.unaVez(); pasos.push(veces); DS.animar.unaVez(); pasos.push(veces);
console.log(JSON.stringify(pasos));
""")
    assert r == [0, 1, 1]


@pytest.mark.parametrize("sin_actividad,esperado", [(True, []), (False, ["sitio.sl.titulo"])])
def test_hoy_sin_plan_esconde_las_tarjetas_vacias(sin_actividad, esperado):
    src = (SITE / "app.js").read_text(encoding="utf-8")
    fuente = src[src.index("function renderHoySinPlan("):src.index("function renderHoy(d)")]
    r = _node("""
const raiz = new Nodo("section"); raiz.replaceChildren = (...x) => { raiz.hijos = x; };
let semIdx = null, semInicial = 0;
const $ = () => raiz; const ui = () => ({ primer_inicio: { sin_actividad: %s } });
const conViajes = () => false; const tarjetasViajeGrupo = () => []; const nada = () => null; const accionRegistrar = () => null; const tarjetaActividades = nada, buildSleepCard = nada, saludoHoy = nada, lineaPendiente = nada, tarjetaViajeHoy = nada, recordatorioCorrida = nada, avisoKeyRechazada = nada, avisoCopiaGithub = nada, avisoReloj = nada, avisoSugerirFcMax = nada, cuentaRegresiva = nada, botonRegistrar = nada, calendarioTocable = () => [], invitaciones = () => ({ arriba: null, abajo: null }), zonaBar = nada;
DS.tarjeta = (o) => o.titulo + (o.accion ? "+" : ""); DS.tiles = nada; DS.estadoVacio = nada;
%s
renderHoySinPlan({ semana_libre: { actividades: 0, } });
console.log(JSON.stringify(raiz.hijos));
""" % (json.dumps(sin_actividad), fuente))
    assert r == esperado


def _registrar(pi, tiene_tarjeta=True):
    return correr("""
PI = %s;
const out = [botonRegistrar(%s)].filter(Boolean);
console.log(JSON.stringify({ grande: out.filter((x) => (x.attrs || {}).class === "pi-registrar ancha").length, accion: accionRegistrar() }));
""" % (json.dumps(pi), json.dumps(tiene_tarjeta)))


def test_con_garmin_el_boton_grande_se_va_y_queda_el_mas():
    r = _registrar({"registrar": "/actividad/nueva", "discreto": True})
    assert r == {"grande": 0, "accion": {"href": "/actividad/nueva", "etiqueta": "sitio.pi.registrar_a"}}


def test_con_garmin_sin_tarjeta_donde_ponerlo_queda_el_boton_grande():
    assert _registrar({"registrar": "/actividad/nueva", "discreto": True}, tiene_tarjeta=False)["grande"] == 1


@pytest.mark.parametrize("pi,grande,accion", [({"registrar": "/r", "discreto": False}, 1, False), ({"registrar": "/r"}, 1, False),
                                              ({"registrar": None, "discreto": True}, 0, False), ({"registrar": None, "discreto": False}, 0, False)])
def test_sin_garmin_datos_viejos_o_sin_permiso(pi, grande, accion):
    r = _registrar(pi)
    assert r["grande"] == grande and (r["accion"] is not None) == accion


@pytest.mark.parametrize("pi,sale", [({"registrar": "/r", "discreto": True}, False), ({"registrar": "/r", "discreto": False}, False),
                                     ({"registrar": "/r"}, True)])
def test_recordatorio_en_hoy_solo_con_datos_viejos(pi, sale):
    src = (SITE / "app.js").read_text(encoding="utf-8")
    fuente = src[src.index("function recordatorioCorrida("):src.index("function renderHoySinPlan(")]
    r = _node("""
const ui = () => ({ primer_inicio: %s, recordatorio_corrida: { url: "/x" } });
%s
const x = recordatorioCorrida(); console.log(JSON.stringify(x === null ? 0 : x.hijos.length));
""" % (json.dumps(pi), fuente))
    assert (r == 1) == sale


def test_tarjeta_con_accion_pone_el_mas_con_aria_label():
    r = _node("""
const t = DS.tarjeta({ titulo: "T", accion: { href: "/r", etiqueta: "Registrar" } }), s = DS.tarjeta({ titulo: "T" });
const a = todos(t).find((x) => x.tag === "a");
console.log(JSON.stringify({ href: a.attrs.href, aria: a.attrs["aria-label"], texto: a.hijos[0].texto ?? a.hijos[0], sin: todos(s).some((x) => x.tag === "a") }));
""")
    assert r["href"] == "/r" and r["aria"] == "Registrar" and r["sin"] is False


@pytest.mark.parametrize("pi,arriba,abajo", [
    ({"sin_actividad": False, "barras": barras("compacta", ["cuenta", "garmin"], "plan")}, None, "pasos"),
    ({"sin_actividad": True, "barras": barras("garmin", ["cuenta"], "garmin")}, "pasos", None),
    ({"sin_actividad": False, "barras": barras("completa", IDS)}, None, "notif"),   # terminados o saltados y ya despedidos
    ({"sin_actividad": True, "barras": barras("completa", IDS)}, None, "notif"),    # sin pasos que ofrecer, nada sube
    ({"pasos": [{"id": "plan", "url": "/a/3/plan/nuevo"}]}, None, "pasos"),         # coach: su lista
    ({}, None, "notif")])
def test_hoy_invita_a_una_sola_cosa(pi, arriba, abajo):
    r = correr("""
PI = %s;
const cual = (n) => n && (clases(n).includes("notif") || (n.attrs || {}).class === "notif" ? "notif" : "pasos");
const i = invitaciones();
console.log(JSON.stringify({ arriba: cual(i.arriba), abajo: cual(i.abajo) }));
""" % json.dumps(pi))
    assert r == {"arriba": arriba, "abajo": abajo}


# --- el orden de Hoy y la sesión de arriba ---

def _hoy(js, *, tarjeta=None, estado="actual", sesiones=None, extras=()):
    """renderHoy y lo de la sesión, con cada pieza de mentiras que devuelve su nombre."""
    src = (SITE / "app.js").read_text(encoding="utf-8")
    marca = "// --- cómo vas mejorando ---"   # la sección de semanas vive en vista_semanas.js
    src = src.replace(marca, (SITE / "vista_semanas.js").read_text(encoding="utf-8") + marca)
    trozo = lambda a, b: src[src.index(a):src.index(b)]   # noqa: E731
    fuente = trozo("const sesionPendiente = ", "// --- cómo vas mejorando ---") + trozo("function renderHoy(d)", "function bloqueCarga(")
    sesiones = [{"id": "a", "estado": "hecha"}, {"id": "b", "estado": "pendiente"}, {"id": "c", "estado": "pendiente"}] if sesiones is None else sesiones
    d = {"semana_hoy_idx": 1, "semanas_hoy": [{"n": 1, "estado": "pasada", "sesiones": [{"id": "b", "estado": "no_hecha"}]},
                                              {"n": 2, "estado": estado, "sesiones": sesiones, "extras": list(extras)}],
         "plan": {"semanas": []}, "hoy": {"semaforo": {}, "tarjeta": {"tipo": "sesion", "sesion_id": "b", "arriba_id": "b"} if tarjeta is None else tarjeta}}
    return _node("""
const raiz = new Nodo("section"); raiz.replaceChildren = (...x) => { raiz.hijos = x; };
const $ = () => raiz; const ui = () => ({}); const semanasHoy = (d) => d.semanas_hoy; const PINTAR = {}; let semIdx = null; const semInicial = 0;
const pieza = (n) => () => n;
const bannerPausa = pieza(null);
const conViajes = () => false; const tarjetaActividades = pieza(null), buildSleepCard = pieza(null), saludoHoy = pieza("saludo"), lineaPendiente = pieza(null), avisoKeyRechazada = pieza("key"), avisoCopiaGithub = pieza(null), avisoReloj = pieza(null), avisoSugerirFcMax = pieza(null), avisoRetomar = pieza("retomar"), botonRegistrar = pieza("registrar"), recordatorioCorrida = pieza(null), tarjetaViajeHoy = pieza(null), tarjetasViajeGrupo = () => [],
  cuentaRegresiva = pieza("cuenta"), resumenSemanaPasada = pieza("pasada"), tarjetaTuSemana = pieza(null), tarjetaResultadoCarrera = pieza("carrera"), pintarSemana = pieza(null),
  invitaciones = () => ({ arriba: null, abajo: "invita" }), CELEBRA_HOY = { pintar: pieza(null) };
const tarjetaPlanTerminado = (d) => (d.hoy.tarjeta.tipo === "plan_terminado" ? "terminado" : null);
const avisoCerrable = (id, p) => `aviso:${id}:${p.texto}`, accionRepetir = pieza(null);
const filaHoy = (e) => `hoy:${e.id}`, filaPendiente = (e) => `pend:${e.id}`, filaHecha = (e) => `hecha:${e.id}`,
  filaNoHecha = (e) => `no:${e.id}`, filaExtra = () => "extra", porqueSesion = pieza(null);
DS.tarjeta = (o, ...x) => ({ titulo: o.titulo, accion: o.accion || null, filas: x }); DS.estadoVacio = () => "vacia"; DS.animar = { entrada() {} };
%s
const d = %s;
%s
""" % (fuente, json.dumps(d), js))


ORDEN = """const out = renderHoy(d); console.log(JSON.stringify(raiz.hijos.map((x) => typeof x === "string" ? x : x.titulo || x.attrs.id)));"""
LISTA = """const c = tarjetaTusCorridas(d, d.semanas_hoy[%d], "mas"); console.log(JSON.stringify({ arriba: tarjetaSigue(d), lista: c }));"""


def test_orden_de_hoy():
    assert _hoy(ORDEN) == ["saludo", "key", "retomar", "sitio.hoy.sigue_t", "registrar", "hoy-semana", "cuenta", "carrera", "pasada", "invita"]


def test_la_sesion_de_arriba_no_se_repite_y_las_demas_van_cerradas():
    r = _hoy(LISTA % 1)
    assert r["arriba"]["filas"] == ["hoy:b"]
    assert r["lista"] == {"titulo": "sitio.otras_corridas", "accion": "mas", "filas": ["hecha:a", "pend:c"]}


def test_el_aviso_de_hoy_queda_a_la_vista_fuera_de_la_fila_cerrada():
    t = {"tipo": "sesion", "sesion_id": "b", "arriba_id": "b", "aviso": "ojo"}
    assert _hoy(LISTA % 1, tarjeta=t)["arriba"]["filas"] == ["hoy:b", "aviso:hoy:ojo"]


def test_ya_corriste_o_algo_intenso_arriba_va_la_siguiente():
    r = _hoy(LISTA % 1, tarjeta={"tipo": "hecha_hoy", "sesion_id": None, "arriba_id": "b"})
    assert r["arriba"]["filas"] == ["pend:b"]


def test_otra_semana_muestra_todas_y_arriba_no_cambia():
    r = _hoy(LISTA % 0)
    assert r["arriba"]["filas"] == ["hoy:b"] and r["lista"]["titulo"] == "sitio.tus_corridas" and r["lista"]["filas"] == ["no:b"]


@pytest.mark.parametrize("tarjeta", [{"tipo": "completa", "arriba_id": None}, {"tipo": "pausa", "arriba_id": None}])
def test_semana_completa_o_en_pausa_no_hay_tarjeta_arriba(tarjeta):
    r = _hoy(LISTA % 1, tarjeta=tarjeta, sesiones=[{"id": "a", "estado": "hecha"}])
    assert r["arriba"] is None and r["lista"]["titulo"] == "sitio.tus_corridas" and r["lista"]["filas"] == ["hecha:a"]
    assert _hoy(ORDEN, tarjeta=tarjeta)[3] == "registrar"


def test_plan_terminado_ocupa_el_lugar_de_la_sesion():
    assert _hoy(ORDEN, tarjeta={"tipo": "plan_terminado", "arriba_id": None})[3:5] == ["terminado", "registrar"]


def test_sin_mas_corridas_no_hay_lista_y_datos_viejos_sin_la_clave():
    r = _hoy(LISTA % 1, sesiones=[{"id": "b", "estado": "pendiente"}], tarjeta={"tipo": "sesion", "sesion_id": "b"})
    assert r["arriba"]["filas"] == ["hoy:b"] and r["lista"] is None
    assert _hoy(LISTA % 1, tarjeta={"tipo": "hecha_hoy", "sesion_id": None, "proxima_id": "c"})["arriba"]["filas"] == ["pend:c"]


def test_gancho_de_la_app_para_refrescar_datos():
    """The Android app calls `AhiDatos.refrescar()` (evaluateJavascript) after a native sync changed data; it reuses recargarDatos."""
    src = (SITE / "vistas.js").read_text(encoding="utf-8")
    assert "window.AhiDatos = { refrescar: () => recargarDatos() };" in src
    assert src.index("async function recargarDatos(") < src.index("window.AhiDatos")


def test_on_the_web_the_watch_step_offers_the_public_stores():
    b = barras("reloj", ["cuenta"], "reloj")
    b["tiendas"] = [{"id": "ios", "url": "https://apps.apple.com/app/id1"}]
    b["pasos"][1] = {"id": "reloj", "hecho": False, "url": None, "saltar": "paso_reloj"}
    r = pintar(b)
    assert ["sitio.pi.reloj_si_ios", "https://apps.apple.com/app/id1"] in r["botones"]


def test_inked_stamps_are_tinted_so_they_read_against_the_hollow_slots():
    css = (SITE / "componentes.css").read_text(encoding="utf-8")
    assert ".pi-sellos g.ps > g > circle:first-child { fill: color-mix(in srgb, var(--accent)" in css


def test_week_dots_carry_weekday_letters_and_mark_today():
    r = _node("""
const estados = ["hecha", "libre", "hecha", "libre", "libre", "futuro", "futuro"], LETRAS = ["L", "M", "M", "J", "V", "S", "D"];
const con = DS.puntosSemana({ dias: estados, etiqueta: "x", iniciales: LETRAS, hoy: 4 }), sin = DS.puntosSemana({ dias: estados, etiqueta: "x" });
const letras = todos(con).filter((x) => ((x.attrs || {}).class || "") === "pt-letra").map((x) => x.hijos[0].texto ?? x.hijos[0]);
const marcados = todos(con).filter((x) => ((x.attrs || {}).class || "").includes("pt-hoy")).length;
console.log(JSON.stringify({ letras, hoy: marcados, sinLetras: todos(sin).some((x) => ((x.attrs || {}).class || "") === "pt-letra") }));
""")
    assert r == {"letras": ["L", "M", "M", "J", "V", "S", "D"], "hoy": 1, "sinLetras": False}


def test_a_done_session_row_says_which_activity_filled_it():
    src = (SITE / "vista_semanas.js").read_text(encoding="utf-8")
    fuente = src[src.index("function resumenHecha("):src.index("const filaHecha")]
    r = _node("""{
const T = (k, v) => `${k}|${v.dist}|${v.min}`, Tm = (k, v) => `${v.n} km`, fmt = (n) => String(n), U = { dist: (x) => x };
%s
console.log(JSON.stringify([resumenHecha({ km: 5, minutos: 31 }), resumenHecha({ minutos: 19 }), resumenHecha(null)]));
}
""" % fuente)
    assert r == ["sitio.hecha_sub|5 km|31", "sitio.hecha_sub_min||19", None]


@pytest.mark.parametrize("ok,avisos", [(True, [["sitio.pi.reloj_sin_listo", False]]), (False, [["sitio.red.fallo", True]])])
def test_no_tengo_reloj_confirma_con_un_aviso_que_quedo_guardado(ok, avisos):
    b = barras("reloj", ["cuenta"], "reloj", ["plan", "grupo", "inbody"])
    b["pasos"][1] = {"id": "reloj", "hecho": False, "url": None, "saltar": "paso_reloj"}
    r = correr("""
PI = { registrar: "/actividad/nueva", barras: %s }; globalThis.EN_APP = false;
const c = tarjetaPrimerosPasos(), boton = botones(c).find((x) => texto(x) === "sitio.pi.reloj_sin");
(async () => { await boton.al.click(); console.log(JSON.stringify({ avisos, posts })); })();
""" % json.dumps(b), ok=ok)
    assert r["avisos"] == avisos and len(r["posts"]) == 1
