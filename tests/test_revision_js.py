"""Revisión JS: defects found by reading the site code, each reproduced here first (chat poll cursor, double retry, small card slots,
photo summary, the reason of a failed send, nested buttons in a summary, CRLF in photo captions). Runs the whole site in node."""
import json
import subprocess
from pathlib import Path

import pytest

from test_pantallas_node import GO, caso_d, pintar

SITE = Path(__file__).resolve().parent.parent / "site"

# Fake network: chat POSTs wait in `cola` until the test answers them; the poll (`?despues=N`) answers like the server does
# (only `id > N`, the list is not consumed) and records N in `pedidos`.
RED = GO + """
const original = globalThis.fetch;
const cola = [];
const servidor = [];
const pedidos = [];
const respuestaJson = (cuerpo, status = 200) => ({ ok: status < 400, status, headers: { get: () => "application/json" }, json: async () => cuerpo });
const camposDe = (body) => (body instanceof URLSearchParams ? Object.fromEntries(body) : Object.fromEntries([...body]));
globalThis.fetch = (url, opciones = {}) => {
  const metodo = (opciones.method || "GET").toUpperCase();
  if (metodo === "POST" && /\\/chat$/.test(String(url))) {
    return new Promise((ok, no) => cola.push({ campos: camposDe(opciones.body), ok, no }));
  }
  const sondeo = String(url).match(/\\/chat\\?despues=(\\d+)/);
  if (metodo === "GET" && sondeo) {
    pedidos.push(Number(sondeo[1]));
    const mensajes = servidor.filter((m) => m.id > Number(sondeo[1]));
    return Promise.resolve(respuestaJson({ mensajes, anteriores: false }));
  }
  return original(url, opciones);
};
let siguienteId = 90000;
const mensajeDe = (campos, extra = {}) => ({ id: ++siguienteId, yo: true, tipo: "texto", texto: campos.texto || "", creado: new Date().toISOString(),
  autor: { id: 1, nombre: "Ana" }, reacciones: [], ...extra });
const confirma = (post, extra) => {
  const mensaje = mensajeDe(post.campos, extra);
  post.ok(respuestaJson(mensaje));
  return mensaje;
};
const rechaza = (post, status, error, codigo) => post.ok(respuestaJson({ error, codigo }, status));
const escribe = async (selector, texto) => {
  const campo = document.querySelector(`${selector} textarea`);
  campo.value = texto;
  campo.toca("input");
  document.querySelector(`${selector} form`).toca("submit");
  await asentar(3);
};
const textos = (selector) => [...document.querySelectorAll(selector)].map((b) => (b.querySelector(".cb-texto") || { textContent: "" }).textContent);
"""


def _correr(web_ctx, ruta_de, guion):
    m, cl, _, _ = caso_d(web_ctx)
    res = pintar(m.capturar(cl), [ruta_de(m)], guion=RED + guion)
    assert res["errores"] == [], "\n".join(res["errores"])[:3000]
    return res["guion"]


def test_poll_cursor_does_not_jump_over_a_message_from_someone_else_when_mine_is_confirmed(web_ctx):
    out = _correr(web_ctx, lambda m: f"#juntos/{m.gid}/chat", """
const out = {};
const visto = chatS.msgs.reduce((max, x) => Math.max(max, x.id), 0);
await escribe("#grupo-chat", "mio");
servidor.push({ id: 90000, yo: false, tipo: "texto", texto: "de Beto", creado: new Date().toISOString(),
  autor: { id: 2, nombre: "Beto" }, reacciones: [] });   // posted after my last poll, before my message
const mio = confirma(cola.shift());   // id 90001 > 90000
servidor.push(mio);
await asentar(20);
await chatPreguntar(chatS);
await asentar(10);
out.pedidos = pedidos.slice(-1);
out.visto = visto;
out.textos = textos("#grupo-chat .chat-items .cb").slice(-2);
return out;
""")
    assert out["pedidos"] == [out["visto"]]
    assert out["textos"] == ["de Beto", "mio"]


@pytest.mark.parametrize("selector, ruta, lista", [("#grupo-chat", lambda m: f"#juntos/{m.gid}/chat", "#grupo-chat .chat-items .cb"),
                                                    (".sn-viaje .chat-chico", lambda m: "#viaje", ".sn-viaje .chat-chico .chc-lista .cb")])
def test_retry_tapped_twice_while_another_send_is_queued_sends_the_message_once(web_ctx, selector, ruta, lista):
    out = _correr(web_ctx, ruta, f"""
const out = {{}};
await asentar(20);
await escribe("{selector}", "falla");
cola.shift().no(new Error("sin red"));
await asentar(20);
await escribe("{selector}", "en cola");   // another send is on its way
const reintentar = document.querySelector("{selector} .cb-reintentar");
reintentar.click();
reintentar.click();
await asentar(5);
out.enviandoYa = textos("{lista}.enviando").includes("falla");
confirma(cola.shift());   // the one in the queue
await asentar(10);
const posts = [];
while (cola.length) {{
  posts.push(cola[0].campos.texto);
  confirma(cola.shift());
  await asentar(10);
}}
out.posts = posts;
await asentar(10);
out.pendientes = (typeof chatS !== "undefined" && chatS ? chatS.pend.length : 0) + Object.values(pendientesChico).reduce((n, l) => n + l.length, 0);
return out;
""")
    assert out["enviandoYa"] is True, selector
    assert out["posts"] == ["falla"], (selector, out)
    assert out["pendientes"] == 0, selector


@pytest.mark.parametrize("selector, ruta", [("#grupo-chat", lambda m: f"#juntos/{m.gid}/chat"), (".sn-viaje .chat-chico", lambda m: "#viaje")])
def test_a_failed_send_says_why_when_the_server_gave_a_known_reason(web_ctx, selector, ruta):
    out = _correr(web_ctx, ruta, f"""
const out = {{}};
await asentar(20);
const motivo = () => {{ const e = document.querySelector("{selector} .cb-motivo"); return e ? e.textContent : null; }};
await escribe("{selector}", "rapido");
rechaza(cola.shift(), 429, "Vas muy rápido. Espera un momento.", "tope");
await asentar(20);
out.tope = {{ motivo: motivo(), reintentar: !!document.querySelector("{selector} .cb-reintentar") }};
document.querySelector("{selector} .cb-reintentar").click();
await asentar(10);
out.sinMotivoAlReintentar = motivo();
rechaza(cola.shift(), 429, "Llegaste al máximo de 30 fotos por día.", "foto_dia");
await asentar(20);
out.fotoDia = {{ motivo: motivo(), reintentar: !!document.querySelector("{selector} .cb-reintentar"),
  quitar: !!document.querySelector("{selector} .cb-quitar") }};
document.querySelector("{selector} .cb-quitar").click();
await asentar(10);
out.trasQuitar = textos("{selector} .cb").includes("rapido");
await escribe("{selector}", "sin red");
cola.shift().no(new Error("sin red"));
await asentar(20);
out.red = {{ motivo: motivo(), reintentar: !!document.querySelector("{selector} .cb-reintentar") }};
return out;
""")
    assert out["tope"] == {"motivo": "Vas muy rápido. Espera un momento.", "reintentar": True}, (selector, out)
    assert out["sinMotivoAlReintentar"] is None, selector
    assert out["fotoDia"] == {"motivo": "Llegaste al máximo de 30 fotos por día.", "reintentar": False, "quitar": True}, (selector, out)
    assert out["trasQuitar"] is False, selector
    assert out["red"] == {"motivo": None, "reintentar": True}, (selector, out)


def test_a_photo_caption_with_line_breaks_matches_the_server_copy_that_uses_crlf(web_ctx):
    out = _correr(web_ctx, lambda m: f"#juntos/{m.gid}/chat", """
const out = {};
const p = chatPendienteCrear(chatS, "uno\\ndos", new Blob(["x"]), "data:image/jpeg;base64,AA");
chatPintar(chatS, { abajo: true });
chatPendienteCoincide(chatS, [{ id: 95000, yo: true, tipo: "texto", texto: "uno\\r\\ndos", foto: { url: "/f/1", ancho: 4, alto: 3 },
  creado: new Date().toISOString(), autor: { id: 1, nombre: "Ana" }, reacciones: [] }]);
out.pendientes = chatS.pend.length;
return out;
""")
    assert out["pendientes"] == 0


def test_small_card_summary_says_photo_for_a_photo_and_is_neutral_before_the_list_arrives(web_ctx):
    out = _correr(web_ctx, lambda m: "#viaje", """
const out = {};
const resumen = () => document.querySelector(".sn-viaje .chc-resumen").textContent;
out.fotoSola = sencilloResumenChico([{ id: 5, yo: true, tipo: "texto", texto: null, foto: { url: "/f/1" }, autor: { id: 1, nombre: "Ana" } }]);
out.fotoConTexto = sencilloResumenChico([{ id: 5, yo: false, tipo: "texto", texto: "mira", foto: { url: "/f/1" }, autor: { id: 2, nombre: "Beto" } }]);
const nodo = sencilloChatChico(-1);   // a card whose group list has not answered
out.antes = nodo.querySelector(".chc-resumen").textContent;
out.vacio = T("sitio.chico.vacio");
return out;
""")
    assert out["fotoSola"] == "Ana: 📷 Foto" or out["fotoSola"] == "Yo: 📷 Foto" or out["fotoSola"].endswith("📷 Foto")
    assert out["fotoConTexto"] == "Beto: mira"
    assert out["antes"] != out["vacio"] and out["antes"] != ""


def test_a_group_card_that_loaded_empty_shows_the_runs_and_monitos_on_a_later_fill(web_ctx):
    out = _correr(web_ctx, lambda m: "#viaje", """
const out = {};
await asentar(30);
const ranura = sencilloRanuras.find((r) => r.nav);
const g = grupoCache.grupos[ranura.id];
const buena = JSON.parse(JSON.stringify(g));
const vacia = JSON.parse(JSON.stringify(g));
vacia.monitos = [];
vacia.corridas = { items: [] };
vacia.admin_url = null;
out.habiaMonitos = (g.monitos || []).length > 0 && !!(g.corridas && g.corridas.items && g.corridas.items.length);
sencilloPintarGrupo(ranura, vacia);
out.ocultoSinDatos = ranura.monitos.hidden && ranura.nav.dCorr.hidden;
sencilloPintarGrupo(ranura, buena);   // a later fill with data (the card was kept: same fingerprint skip)
out.visibleDespues = !ranura.monitos.hidden && !ranura.nav.dCorr.hidden && ranura.monitos.querySelectorAll(".gm-uno").length > 0;
return out;
""")
    assert out["habiaMonitos"] is True
    assert out["ocultoSinDatos"] is True
    assert out["visibleDespues"] is True


def test_viajes_skip_path_asks_for_invitations_again(web_ctx):
    out = _correr(web_ctx, lambda m: "#viaje", """
const out = {};
await asentar(20);
let pedidasInv = 0;
const previo = globalThis.fetch;
globalThis.fetch = (url, opciones = {}) => {
  if (String(url) === "/api/invitaciones") {
    pedidasInv += 1;
    return Promise.resolve(respuestaJson({ invitaciones: pedidasInv > 1 ? [{ id: 7, grupo: "Los Corredores", de: "Beto", miembros: 3 }] : [] }));
  }
  return previo(url, opciones);
};
await go("#hoy");
await go("#viaje");
await asentar(20);
await go("#hoy");
await go("#viaje");
await asentar(20);
out.pedidas = pedidasInv;
out.tarjetas = document.querySelectorAll(".sn-invs .sn-inv").length;
return out;
""")
    assert out["pedidas"] >= 1 and out["tarjetas"] == 1, out


NODE_DETALLES = r"""
let handler = null;
global.window = { matchMedia: () => ({ matches: false }) };
global.CSS = { supports: () => false };
global.getComputedStyle = () => ({ getPropertyValue: () => "" });
global.document = { addEventListener: (tipo, fn, captura) => { if (tipo === "click" && captura) handler = fn; }, documentElement: {} };
require(process.argv[1]);
const crear = () => {
  const detalles = { tagName: "DETAILS", classList: { contains: () => false }, animate: () => ({}), open: false };
  const resumen = { parentElement: detalles, contains: (n) => n === resumen || n === boton || n === texto };
  const boton = { closest: (s) => (/button/.test(s) ? boton : resumen.closest(s)) };
  const texto = { closest: (s) => (/summary/.test(s) ? resumen : null) };
  resumen.closest = (s) => (/summary/.test(s) ? resumen : null);
  detalles.firstElementChild = resumen;
  boton.closest = (s) => (/button/.test(s) ? boton : /summary/.test(s) ? resumen : null);
  return { detalles, boton, texto };
};
const probar = (cual) => {
  const { boton, texto } = crear();
  let evitado = false;
  try { handler({ target: cual === "boton" ? boton : texto, preventDefault: () => { evitado = true; } }); } catch (e) { /* the fake has no layout */ }
  return evitado;
};
console.log(JSON.stringify({ boton: probar("boton"), texto: probar("texto") }));
"""


def test_a_click_on_a_button_inside_a_summary_does_not_toggle_the_details():
    r = subprocess.run(["node", "-e", NODE_DETALLES, str(SITE / "detalles.js")], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr[-2000:]
    visto = json.loads(r.stdout.strip().splitlines()[-1])
    assert visto["texto"] is True, visto
    assert visto["boton"] is False, visto
