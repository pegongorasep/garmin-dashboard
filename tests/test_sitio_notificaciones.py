"""R5: lo que hace el navegador con las notificaciones (node, navegador falso): qué tarjeta toca en Hoy, re-suscribir sin tocar,
activar con un toque, el interruptor de /notificaciones y que el coach nunca toque nada. Sin red."""
import json
import shutil
from pathlib import Path

import pytest

from test_sitio_arte import SITE, _node

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="sin node")

PAGINA = Path(__file__).resolve().parent.parent / "web" / "estaticos" / "notificaciones.js"

# Navegador falso. `E` (se puede cambiar antes de cada caso): soporta, permiso, respuesta del permiso, suscripción previa, si
# suscribirse truena, agente, si la app está instalada y lo que contesta el servidor.
NAVEGADOR = """
const E = Object.assign({ soporta: true, permiso: "granted", responde: "granted", sub: null, truena: null, agente: "Android", instalada: false, activa: true, red: true }, %s);
const posts = [], hechos = [];
const llave = (t) => new Uint8Array(Buffer.from(t, "base64url")).buffer;
const nueva = (nombre, clave) => ({ endpoint: "https://push/" + nombre, options: { applicationServerKey: llave(clave) },
  toJSON: () => ({ keys: { p256dh: "p", auth: "a" } }), unsubscribe: async () => { hechos.push("baja"); E.sub = null; } });
if (E.sub) E.sub = nueva("vieja", E.sub);
const pushManager = { getSubscription: async () => E.sub, subscribe: async (o) => { hechos.push("suscribe"); if (E.truena) { const x = new Error(E.truena); x.name = E.truena; throw x; }
  return (E.sub = nueva("nueva", Buffer.from(o.applicationServerKey).toString("base64url"))); } };
const nav = { userAgent: E.agente, maxTouchPoints: 0, standalone: E.instalada };
const win = { matchMedia: () => ({ matches: false }) };
if (E.soporta) {
  nav.serviceWorker = { register: async () => ({}), ready: Promise.resolve({ pushManager }) };
  win.PushManager = function () {};
  win.Notification = { get permission() { return E.permiso; }, requestPermission: async () => { hechos.push("pide"); E.permiso = E.responde; return E.permiso; } };
}
Object.defineProperty(globalThis, "navigator", { value: nav, configurable: true });
globalThis.window = win;
globalThis.fetch = async (url, o) => { if (!E.red) throw new Error("sin red"); posts.push([url, Object.fromEntries(o.body)]); return { ok: true, status: 200, json: async () => ({ ok: true, activa: E.activa }) }; };
const CLAVE = "QUJD";
const cuenta = (estado) => ({ estado, clave: CLAVE, csrf: "c" });
"""


def correr(js, **entorno):
    fuente = (SITE / "notif.js").read_text(encoding="utf-8")
    return _node(NAVEGADOR % json.dumps(entorno) + fuente + "\n(async () => {" + js + "})();")


def ver(entorno, estado, toque=False):
    return correr(f"console.log(JSON.stringify(NOTIF.tarjeta({json.dumps(estado)}, {json.dumps(toque)})));", **entorno)


IPHONE = {"soporta": False, "agente": "iPhone"}


@pytest.mark.parametrize("entorno, estado, toque, esperada", [
    ({"permiso": "default"}, "sin_elegir", False, "invitar"),
    ({"permiso": "granted"}, "sin_elegir", False, None),
    ({"permiso": "denied"}, "sin_elegir", False, None),
    ({"permiso": "default"}, "encendidas", False, "aqui"),
    ({"permiso": "granted"}, "encendidas", False, None),
    ({"permiso": "granted"}, "encendidas", True, "aqui"),
    ({"permiso": "denied"}, "encendidas", True, None),
    ({"permiso": "default"}, "apagadas", False, None),
    ({"permiso": "granted"}, "apagadas", True, None),
    (IPHONE, "sin_elegir", False, "iphone"),
    (IPHONE, "encendidas", False, "iphone"),
    (IPHONE, "apagadas", False, None),
    ({**IPHONE, "instalada": True}, "encendidas", False, None),   # instalada y sin soporte (iOS viejo): nada que explicar
    ({"soporta": False}, "encendidas", False, None),
    ({"permiso": "default"}, None, False, None),
])
def test_que_tarjeta_toca(entorno, estado, toque, esperada):
    assert ver(entorno, estado, toque) == esperada


def sincronizar(estado, **entorno):
    return correr(f"""const r = await NOTIF.sincronizar(cuenta({json.dumps(estado)}));
console.log(JSON.stringify({{ r, posts, hechos }}));""", **entorno)


def test_encendidas_reusa_la_suscripcion_sin_pedir_nada():
    r = sincronizar("encendidas", sub="QUJD")
    assert r["r"] == "lista" and r["hechos"] == []
    assert r["posts"] == [["/notificaciones/suscribir", {"endpoint": "https://push/vieja", "p256dh": "p", "auth": "a", "auto": "1", "csrf": "c"}]]


def test_encendidas_sin_suscripcion_o_con_otra_llave_la_crea():
    r = sincronizar("encendidas")
    assert r["r"] == "lista" and r["hechos"] == ["suscribe"] and r["posts"][0][1]["endpoint"] == "https://push/nueva"
    r = sincronizar("encendidas", sub="WFla")
    assert r["hechos"] == ["baja", "suscribe"] and r["posts"][0][1]["auto"] == "1"


def test_si_el_navegador_exige_un_toque_lo_dice():
    r = sincronizar("encendidas", truena="NotAllowedError")
    assert r["r"] == "toque" and r["posts"] == [] and "pide" not in r["hechos"]


@pytest.mark.parametrize("permiso", ["default", "denied"])
def test_encendidas_sin_permiso_no_hace_nada(permiso):
    assert sincronizar("encendidas", permiso=permiso) == {"r": None, "posts": [], "hechos": []}


@pytest.mark.parametrize("estado", ["apagadas", "sin_elegir"])
def test_sin_encender_solo_avisa_de_la_suscripcion_que_haya(estado):
    r = sincronizar(estado, sub="WFla", activa=False)
    assert r["r"] is None and r["hechos"] == []   # ni crea ni da de baja: el servidor la libera si era de otra cuenta
    assert [p[1]["auto"] for p in r["posts"]] == ["1"] and r["posts"][0][1]["endpoint"] == "https://push/vieja"
    assert sincronizar(estado) == {"r": None, "posts": [], "hechos": []}


def test_sincronizar_nunca_truena_ni_actua_sin_cuenta():
    assert sincronizar("encendidas", sub="QUJD", red=False)["r"] is None
    assert sincronizar("encendidas", soporta=False)["r"] is None
    r = correr("console.log(JSON.stringify({ r: await NOTIF.sincronizar(null), posts, hechos }));")
    assert r == {"r": None, "posts": [], "hechos": []}


def test_activar_pide_permiso_primero_y_enciende():
    r = correr("""const r = await NOTIF.activar(cuenta("encendidas")); console.log(JSON.stringify({ r, posts, hechos }));""", permiso="default")
    assert r["r"] == "lista" and r["hechos"] == ["pide", "suscribe"] and "auto" not in r["posts"][0][1]
    r = correr("""const r = await NOTIF.activar(cuenta("encendidas")); console.log(JSON.stringify({ r, posts, hechos }));""", permiso="default", responde="denied")
    assert r == {"r": "sin_permiso", "posts": [], "hechos": ["pide"]}


# --- la tarjeta de Hoy (app.js) ---

def hoy(js, *, estado="encendidas", coach=False, guardado=None, **entorno):
    src = (SITE / "app.js").read_text(encoding="utf-8")
    fuente = src[src.index("function cuentaNotif("):src.index("/** Cuenta regresiva de la carrera")]
    stubs = """
const guardado = %s, atrib = { csrf: "c", notif: %s, notifClave: CLAVE }; const $ = () => ({ dataset: atrib });
const deCoach = () => %s; let pintados = 0; const renderHoy = () => { pintados++; }; const datos = {}; const ui = () => ({});
globalThis.location = {}; globalThis.localStorage = { getItem: (k) => guardado[k] ?? null, setItem: (k, v) => { guardado[k] = v; } };
DS.aviso = (p) => ({ ...p, quitado: false, remove() { this.quitado = true; } });
""" % (json.dumps(guardado or {}), json.dumps(estado), json.dumps(coach))
    notif = (SITE / "notif.js").read_text(encoding="utf-8")
    return _node(NAVEGADOR % json.dumps(entorno) + stubs + notif + fuente + "\n(async () => {" + js + "})();")


VER = """const c = tarjetaNotificaciones(); console.log(JSON.stringify(c && { t: c.titulo, x: c.texto, boton: c.accion && c.accion.texto }));"""


def test_hoy_pinta_cada_tarjeta():
    assert hoy(VER, permiso="default") == {"t": "sitio.notif.aqui_t", "x": "sitio.notif.aqui_x", "boton": "sitio.notif.card_boton"}
    assert hoy(VER, estado="sin_elegir", permiso="default")["t"] == "sitio.notif.card_t"
    assert hoy(VER, **IPHONE) == {"t": "sitio.notif.iphone_t", "x": "sitio.notif.iphone_x", "boton": None}
    assert hoy(VER, estado="apagadas", permiso="default") is None
    assert hoy(VER, permiso="denied") is None


def test_hoy_cerrar_la_quita_en_ese_telefono_y_cada_una_aparte():
    r = hoy("""const c = tarjetaNotificaciones(); c.onEntendido(); console.log(JSON.stringify({ quitado: c.quitado, guardado, otra: tarjetaNotificaciones() }));""", permiso="default")
    assert r == {"quitado": True, "guardado": {"notif-aqui": "1"}, "otra": None}
    assert hoy(VER, permiso="default", guardado={"notif-tarjeta": "1"})["t"] == "sitio.notif.aqui_t"
    assert hoy(VER, estado="sin_elegir", permiso="default", guardado={"notif-tarjeta": "1"}) is None


def test_hoy_un_toque_activa_y_quita_la_tarjeta_si_no_respondio_se_queda():
    js = """const c = tarjetaNotificaciones(); await c.accion.onclick(); console.log(JSON.stringify({ quitado: c.quitado, posts, hechos, guardado }));"""
    r = hoy(js, permiso="default")
    assert r["quitado"] and r["hechos"] == ["pide", "suscribe"] and len(r["posts"]) == 1 and r["guardado"] == {}
    r = hoy(js, permiso="default", responde="default")
    assert not r["quitado"] and r["posts"] == []
    assert not hoy(js, permiso="default", red=False)["quitado"]


def test_hoy_si_hace_falta_un_toque_repinta_con_la_tarjeta():
    r = hoy("""const antes = tarjetaNotificaciones(); await sincronizarNotificaciones();
console.log(JSON.stringify({ antes, pintados, despues: tarjetaNotificaciones().titulo }));""", truena="NotAllowedError")
    assert r == {"antes": None, "pintados": 1, "despues": "sitio.notif.aqui_t"}


@pytest.mark.parametrize("estado", ["encendidas", "sin_elegir", "apagadas"])
def test_el_coach_nunca_suscribe_ni_invita(estado):
    for permiso in ("default", "granted"):
        r = hoy("""await sincronizarNotificaciones(); console.log(JSON.stringify({ t: tarjetaNotificaciones(), posts, hechos }));""",
                estado=estado, coach=True, permiso=permiso, sub="QUJD")
        assert r == {"t": None, "posts": [], "hechos": []}


def test_la_app_sincroniza_al_abrir_y_carga_notif_antes_de_app():
    vistas = (SITE / "vistas.js").read_text(encoding="utf-8")
    assert "sincronizarNotificaciones();" in vistas[vistas.index("async function iniciar()"):vistas.index("async function recargarDatos")]
    html = (SITE / "index.html").read_text(encoding="utf-8")
    assert html.index('"notif.js"') < html.index('"app.js"')


# --- el interruptor de /notificaciones ---

def pagina(js, *, estado="sin_elegir", **entorno):
    textos = ("cargando", "aqui", "falta", "apagadas", "nosoporta", "iphone", "bloqueado", "error")
    stubs = """
const nodo = (extra) => Object.assign({ al: {}, addEventListener(e, f) { this.al[e] = f; } }, extra);
const els = { "notif-app": nodo({ dataset: Object.assign({ estado: %s, clave: CLAVE }, Object.fromEntries(%s.map((k) => [k, k]))) }),
  "notif-encendidas": nodo({ checked: %s }), "notif-estado": nodo({ textContent: "" }), "notif-aqui": nodo({ hidden: true }) };
document.getElementById = (i) => els[i]; document.currentScript = { dataset: { csrf: "c" } };
const casilla = els["notif-encendidas"], boton = els["notif-aqui"];
const reposo = () => new Promise((r) => setImmediate(r));
const foto = () => [els["notif-estado"].textContent, !boton.hidden, casilla.checked];
""" % (json.dumps(estado), json.dumps(textos), json.dumps(estado == "encendidas"))
    fuentes = (SITE / "notif.js").read_text(encoding="utf-8") + PAGINA.read_text(encoding="utf-8")
    return _node(NAVEGADOR % json.dumps(entorno) + stubs + fuentes + "\n(async () => { await reposo();" + js + "})();")


CAMBIAR = """const antes = foto(); casilla.checked = %s; casilla.al.change(); await reposo(); console.log(JSON.stringify({ antes, despues: foto(), posts, hechos }));"""


def test_pagina_encender_pide_permiso_y_suscribe():
    r = pagina(CAMBIAR % "true", permiso="default")
    assert r["antes"] == ["apagadas", False, False] and r["despues"] == ["aqui", False, True]
    assert r["hechos"] == ["pide", "suscribe"] and [p[0] for p in r["posts"]] == ["/notificaciones/suscribir"]


def test_pagina_encender_sin_dar_permiso_deja_la_cuenta_encendida_y_ofrece_el_boton():
    r = pagina(CAMBIAR % "true", permiso="default", responde="default")
    assert r["despues"] == ["falta", True, True] and r["posts"] == [["/notificaciones/cuenta", {"encendidas": "1", "csrf": "c"}]]
    r = pagina("""boton.al.click(); await reposo(); console.log(JSON.stringify({ f: foto(), hechos }));""", estado="encendidas", permiso="default")
    assert r == {"f": ["aqui", False, True], "hechos": ["pide", "suscribe"]}


def test_pagina_apagar_solo_cambia_la_cuenta():
    r = pagina(CAMBIAR % "false", estado="encendidas", sub="QUJD")
    assert r["antes"] == ["aqui", False, True] and r["despues"] == ["apagadas", False, False]
    assert r["posts"][-1] == ["/notificaciones/cuenta", {"encendidas": "0", "csrf": "c"}] and "baja" not in r["hechos"]


@pytest.mark.parametrize("entorno, texto", [(IPHONE, "iphone"), ({"soporta": False}, "nosoporta"), ({"permiso": "denied"}, "bloqueado")])
def test_pagina_en_un_aparato_que_no_puede_igual_enciende_la_cuenta(entorno, texto):
    r = pagina(CAMBIAR % "true", **entorno)
    assert r["despues"] == [texto, False, True] and r["posts"] == [["/notificaciones/cuenta", {"encendidas": "1", "csrf": "c"}]] and r["hechos"] == []


def test_pagina_sin_red_regresa_el_interruptor():
    r = pagina(CAMBIAR % "false", estado="encendidas", red=False)
    assert r["despues"] == ["error", False, True]
