"""P4: optimistic chat (the message shows at once, dimmed; the server's copy replaces it without a duplicate; a failure says so and
keeps the text), the page-refresh function, and skeletons instead of the logo loader. Runs the whole site in node (dom_sitio.js)."""
import re
from pathlib import Path

from test_pantallas_node import GO, caso_d, pintar

SITE = Path(__file__).resolve().parent.parent / "site"

# A fake network on top of the page's `fetch`: chat POSTs wait in `cola` until the test answers or rejects them; polling GETs
# (`?despues=`) answer with `servidor`; the rest is served as captured.
RED = GO + """
const original = globalThis.fetch;
const cola = [];
const servidor = [];
const camposDe = (body) => (body instanceof URLSearchParams ? Object.fromEntries(body) : Object.fromEntries([...body]));
globalThis.fetch = (url, opciones = {}) => {
  const metodo = (opciones.method || "GET").toUpperCase();
  if (metodo === "POST" && /\\/chat$/.test(String(url))) {
    return new Promise((ok, no) => cola.push({ campos: camposDe(opciones.body), ok, no }));
  }
  if (metodo === "GET" && /\\/chat\\?despues=/.test(String(url))) {
    const respuesta = { mensajes: servidor.splice(0), anteriores: false };
    return Promise.resolve({ ok: true, status: 200, headers: { get: () => "application/json" }, json: async () => respuesta });
  }
  return original(url, opciones);
};
let siguienteId = 90000;
const mensajeDe = (campos, extra = {}) => ({ id: ++siguienteId, yo: true, tipo: "texto", texto: campos.texto || "", creado: new Date().toISOString(),
  autor: { id: 1, nombre: "Ana" }, reacciones: [], ...extra });
const confirma = (post, extra) => {
  const mensaje = mensajeDe(post.campos, extra);
  post.ok({ ok: true, status: 200, headers: { get: () => "application/json" }, json: async () => mensaje });
  return mensaje;
};
const escribeYa = (selector, texto) => {
  const campo = document.querySelector(`${selector} textarea`);
  campo.value = texto;
  campo.toca("input");
  document.querySelector(`${selector} form`).toca("submit");
  return campo;
};
const escribe = async (selector, texto) => {
  const campo = escribeYa(selector, texto);
  await asentar(3);   // the send is queued behind the previous one: it leaves on the next turn
  return campo;
};
const resumen = (lista) => lista.map((b) => ({
  texto: b.querySelector(".cb-texto") ? b.querySelector(".cb-texto").textContent : "",
  enviando: b.classList.contains("enviando"), fallo: b.classList.contains("fallo"), entra: b.classList.contains("cb-entra"),
  reintentar: !!b.querySelector(".cb-reintentar"),
}));
const grande = () => resumen(document.querySelectorAll("#grupo-chat .chat-items .cb"));
const chico = () => resumen(document.querySelectorAll(".sn-viaje .chat-chico .chc-lista .cb"));
const propios = (lista, texto) => lista.filter((b) => b.texto === texto);
"""


def _correr(web_ctx, ruta_de, guion):
    m, cl, _, _ = caso_d(web_ctx)
    res = pintar(m.capturar(cl), [ruta_de(m)], guion=RED + guion)
    assert res["errores"] == [], "\n".join(res["errores"])[:3000]
    return res["guion"]


def test_big_chat_message_shows_at_once_and_becomes_firm_without_a_duplicate(web_ctx):
    out = _correr(web_ctx, lambda m: f"#juntos/{m.gid}/chat", """
const out = {};
const antes = grande().length;
const campo = escribeYa("#grupo-chat", "hola equipo");
out.enSeguida = propios(grande(), "hola equipo");
out.campoVacio = campo.value === "";
out.conFoco = document.activeElement === campo;
out.suma = grande().length - antes;
await asentar(3);
out.posts = cola.length;
confirma(cola.shift());
await asentar(20);
out.firme = propios(grande(), "hola equipo");
out.suma2 = grande().length - antes;
out.pendientes = chatS.pend.length;
return out;
""")
    assert len(out["enSeguida"]) == 1 and out["enSeguida"][0]["enviando"] and not out["enSeguida"][0]["fallo"]
    assert out["campoVacio"] and out["conFoco"] and out["posts"] == 1 and out["suma"] == 1
    assert len(out["firme"]) == 1 and out["firme"][0]["enviando"] is False and out["firme"][0]["fallo"] is False
    assert out["suma2"] == 1 and out["pendientes"] == 0


def test_big_chat_server_copy_arriving_by_polling_first_does_not_duplicate(web_ctx):
    out = _correr(web_ctx, lambda m: f"#juntos/{m.gid}/chat", """
const out = {};
await escribe("#grupo-chat", "por el sondeo");
const post = cola.shift();
servidor.push(mensajeDe(post.campos));   // the poll lists my message before my POST has answered
await chatPreguntar(chatS);
await asentar(10);
out.trasSondeo = propios(grande(), "por el sondeo");
out.pendientes = chatS.pend.length;
confirma(post, { id: servidor.length ? 0 : siguienteId });   // same id as the polled copy
await asentar(20);
out.alFinal = propios(grande(), "por el sondeo");
out.ids = chatS.msgs.filter((x) => x.texto === "por el sondeo").length;
return out;
""")
    assert len(out["trasSondeo"]) == 1 and out["trasSondeo"][0]["enviando"] is False and out["pendientes"] == 0
    assert len(out["alFinal"]) == 1 and out["ids"] == 1


def test_big_chat_failure_marks_the_bubble_keeps_the_text_and_retry_sends_the_same(web_ctx):
    out = _correr(web_ctx, lambda m: f"#juntos/{m.gid}/chat", """
const out = {};
await escribe("#grupo-chat", "no llega");
cola.shift().no(new Error("sin red"));
await asentar(20);
out.fallo = propios(grande(), "no llega");
out.rotulo = document.querySelector("#grupo-chat .cb-reintentar").textContent;
document.querySelector("#grupo-chat .cb-reintentar").click();
await asentar(10);
out.reintento = { posts: cola.length, texto: cola[0].campos.texto, enviando: propios(grande(), "no llega")[0].enviando };
confirma(cola.shift());
await asentar(20);
out.firme = propios(grande(), "no llega");
return out;
""")
    assert len(out["fallo"]) == 1 and out["fallo"][0]["fallo"] and out["fallo"][0]["reintentar"]
    assert out["rotulo"] == "No se envió · Reintentar"
    assert out["reintento"] == {"posts": 1, "texto": "no llega", "enviando": True}
    assert len(out["firme"]) == 1 and not out["firme"][0]["fallo"] and not out["firme"][0]["enviando"]


def test_big_chat_photo_follows_the_same_rule_and_order_is_the_servers(web_ctx):
    out = _correr(web_ctx, lambda m: f"#juntos/{m.gid}/chat", """
const out = {};
const foto = new Blob(["x"]);
const p = chatPendienteCrear(chatS, "", foto, "data:image/jpeg;base64,AA");
chatPintar(chatS, { abajo: true });
chatPendienteEnviar(chatS, p);
await asentar(5);
out.enCamino = document.querySelectorAll("#grupo-chat .cb.enviando .cb-foto-img").length;
const primero = cola.shift();
out.conFoto = primero.campos.foto !== undefined;
primero.no(new Error("sin red"));
await asentar(20);
out.fallo = document.querySelectorAll("#grupo-chat .cb.fallo .cb-reintentar").length;
document.querySelector("#grupo-chat .cb-reintentar").click();
await asentar(10);
out.reenvioConFoto = cola[0].campos.foto !== undefined;
confirma(cola.shift(), { texto: null, foto: { url: "/f/1", ancho: 4, alto: 3 } });
await asentar(20);
out.pendientes = chatS.pend.length;
out.fotos = document.querySelectorAll("#grupo-chat .cb-foto").length;
// order: two messages sent back to back go out one at a time and end in the order they were typed, after what was already there
await escribe("#grupo-chat", "uno");
await escribe("#grupo-chat", "dos");
await asentar(5);
out.enCola = cola.length;
out.visiblesEnCamino = grande().slice(-2).map((b) => [b.texto, b.enviando]);
const a = confirma(cola.shift());
await asentar(10);
out.segundoSale = cola.length;
const b = confirma(cola.shift());
await asentar(20);
out.orden = grande().slice(-2).map((x) => x.texto);
out.idsEnOrden = chatS.msgs.slice(-3).map((x) => x.id);
return out;
""")
    assert out["enCamino"] == 1 and out["conFoto"] and out["fallo"] == 1 and out["reenvioConFoto"]
    assert out["pendientes"] == 0 and out["fotos"] >= 1
    assert out["enCola"] == 1 and out["visiblesEnCamino"] == [["uno", True], ["dos", True]]
    assert out["segundoSale"] == 1 and out["orden"] == ["uno", "dos"]
    assert out["idsEnOrden"] == sorted(out["idsEnOrden"])


def test_small_chat_message_shows_at_once_fails_with_retry_and_confirms_in_place(web_ctx):
    out = _correr(web_ctx, lambda m: "#viaje", """
const out = {};
await asentar(20);
const antes = chico().length;
const campo = await escribe(".sn-viaje .chat-chico", "desde la tarjeta");
out.enSeguida = propios(chico(), "desde la tarjeta");
out.campoVacio = campo.value === "";
out.suma = chico().length - antes;
cola.shift().no(new Error("sin red"));
await asentar(20);
out.fallo = propios(chico(), "desde la tarjeta");
document.querySelector(".sn-viaje .chat-chico .cb-reintentar").click();
await asentar(10);
out.texto = cola[0].campos.texto;
confirma(cola.shift());
await asentar(20);
out.firme = propios(chico(), "desde la tarjeta");
out.suma2 = chico().length - antes;
return out;
""")
    assert len(out["enSeguida"]) == 1 and out["enSeguida"][0]["enviando"] and out["campoVacio"] and out["suma"] == 1
    assert len(out["fallo"]) == 1 and out["fallo"][0]["fallo"] and out["fallo"][0]["reintentar"]
    assert out["texto"] == "desde la tarjeta"
    assert len(out["firme"]) == 1 and not out["firme"][0]["enviando"] and not out["firme"][0]["fallo"] and out["suma2"] == 1


def test_small_chat_failed_message_survives_a_repaint(web_ctx):
    out = _correr(web_ctx, lambda m: "#viaje", """
const out = {};
await asentar(20);
await escribe(".sn-viaje .chat-chico", "sigue aquí");
cola.shift().no(new Error("sin red"));
await asentar(20);
repintarVistas();
await asentar(30);
out.tras = propios(chico(), "sigue aquí");
return out;
""")
    assert len(out["tras"]) == 1 and out["tras"][0]["fallo"] and out["tras"][0]["reintentar"]


def test_refresh_function_repaints_coalesces_and_answers_false_without_network(web_ctx):
    out = _correr(web_ctx, lambda m: "#viaje", """
const out = {};
const original2 = globalThis.fetch;
let pedidosDatos = 0;
let modo = "bien";
globalThis.fetch = (url, opciones = {}) => {
  if (String(url).startsWith("data.json")) {
    pedidosDatos += 1;
    if (modo === "red") return Promise.reject(new Error("sin red"));
    if (modo === "500") return Promise.resolve({ ok: false, status: 500, json: async () => ({}) });
    const copia = JSON.parse(JSON.stringify(datos));   // a fresh object, as the network would give
    return Promise.resolve({ ok: true, status: 200, json: async () => copia });
  }
  return original2(url, opciones);
};
let repintados = 0;
const repintarOriginal = repintarVistas;
repintarVistas = () => { repintados += 1; return repintarOriginal(); };
const viejos = datos;
const a = AhiDatos.actualizar();
const b = AhiDatos.actualizar();
out.mismaPromesa = a === b;
out.resultado = await a;
out.pedidos = pedidosDatos;
out.repintados = repintados;
out.datosNuevos = datos !== viejos;
modo = "red";
out.sinRed = await AhiDatos.actualizar();
modo = "500";
out.error500 = await AhiDatos.actualizar();
modo = "bien";
out.despues = await AhiDatos.actualizar();
out.total = pedidosDatos;
return out;
""")
    assert out["mismaPromesa"] and out["resultado"] is True and out["pedidos"] == 1 and out["repintados"] == 1 and out["datosNuevos"]
    assert out["sinRed"] is False and out["error500"] is False and out["despues"] is True and out["total"] == 4


def test_refresh_with_notice_resolves_early_and_vibrates(web_ctx):
    out = _correr(web_ctx, lambda m: "#viaje", """
const out = {};
const original2 = globalThis.fetch;
let modo = "bien";
let soltarGrupo = null;
const pedidos = [];
globalThis.fetch = (url, opciones = {}) => {
  const u = String(url);
  pedidos.push(u);
  if (u.startsWith("data.json")) {
    if (modo === "500") return Promise.resolve({ ok: false, status: 500, json: async () => ({}) });
    const copia = JSON.parse(JSON.stringify(datos));
    if (modo === "cambia") copia.ui.huella_prueba = "otra";
    return Promise.resolve({ ok: true, status: 200, json: async () => copia });
  }
  if (/^\\/api\\/grupos\\/\\d+$/.test(u)) return new Promise((res) => { soltarGrupo = () => res({ ok: true, status: 200, json: async () => ({}) }); });
  return original2(url, opciones);
};
const pulsos = [];
window.AhiApp = { vibra: (k) => pulsos.push(k) };
grupoCache.grupos["7"] = { id: 7 };
out.sinOpcion = await AhiDatos.actualizar();
out.avisoSinOpcion = !!document.getElementById("toast-accion");
out.alDia = (await AhiDatos.actualizar({ aviso: true }), (document.getElementById("toast-accion") || {}).textContent);
pulsos.length = 0;
modo = "cambia";
await AhiDatos.actualizar({ aviso: true });
out.conCambio = (document.getElementById("toast-accion") || {}).textContent;
modo = "bien";
await AhiDatos.actualizar();
pulsos.length = 0;
out.resuelveConGrupoColgado = await Promise.race([AhiDatos.actualizar({ aviso: true }), new Promise((r) => setTimeout(() => r("colgado"), 2000))]);
out.avisoOk = (document.getElementById("toast-accion") || {}).textContent;
out.pulsosOk = pulsos.slice();
if (soltarGrupo) soltarGrupo();
modo = "500";
pulsos.length = 0;
out.falla = await AhiDatos.actualizar({ aviso: true });
const toast = document.getElementById("toast-accion") || {};
out.avisoMal = toast.textContent;
out.avisoMalClase = toast.className;
out.pulsosMal = pulsos.slice();
window.AhiApp = { vibra: () => { throw new Error("boom"); } };
vibrarApp("toque");
delete window.AhiApp;
vibrarApp("toque");
out.sinPuente = true;
return out;
""")
    assert out["sinOpcion"] is True and out["avisoSinOpcion"] is False
    assert out["alDia"] == "Ya estás al día" and out["conCambio"] == "Actualizado"
    assert out["resuelveConGrupoColgado"] is True and out["avisoOk"] == "Ya estás al día" and out["pulsosOk"] == ["listo"]
    assert out["falla"] is False and out["avisoMal"] == "No se pudo actualizar" and "malo" in out["avisoMalClase"] and out["pulsosMal"] == []
    assert out["sinPuente"]


def test_skeleton_screens_no_longer_use_the_logo_loader():
    """The logo loader (`DS.cargando`) stays only for the app start (`#carga`, painted by index.html/vistas.js) and the catalog."""
    permitidos = {"componentes.js", "catalogo.js"}   # the definition, and its sample in /diseno
    usan = {p.name for p in SITE.glob("*.js") if re.search(r"DS\.cargando\(", p.read_text(encoding="utf-8"))}
    assert usan <= permitidos, usan - permitidos
    for nombre, forma in {"vista_chat.js": "chat", "vista_actividades.js": "filas", "vista_progreso.js": "tarjeta",
                          "vista_grupo.js": "grupo", "vista_feed.js": "persona"}.items():
        assert f'DS.esqueletoPagina("{forma}"' in (SITE / nombre).read_text(encoding="utf-8"), nombre
    assert 'DS.esqueletoPagina("monito"' in (SITE / "vista_progreso.js").read_text(encoding="utf-8")
    nav = (SITE / "componentes_nav.js").read_text(encoding="utf-8")
    assert 'role: "status", "aria-busy": "true"' in nav and "solo-lector" in nav
    css = (SITE / "componentes.css").read_text(encoding="utf-8")
    assert "prefers-reduced-motion: reduce) { .esq { animation: none; }" in css and "@media (prefers-reduced-motion: reduce) { .cb-entra" in css


def test_day_separator_only_moves_forward_and_never_repeats_hoy(web_ctx):
    """P: notices and messages compare the same local days; a timestamp out of order never adds a second «Hoy» below newer lines."""
    out = _correr(web_ctx, lambda m: f"#juntos/{m.gid}/chat", """
const ahoraIso = new Date().toISOString(), ayer = new Date(Date.now() - 86400000).toISOString();
const S = chatS;
S.pend = [];
const m = (id, creado, tipo = "texto") => ({ id, tipo, yo: false, texto: `t${id}`, creado, autor: { id: 7, nombre: "Otra" }, reacciones: [] });
S.msgs = [m(1, ayer), m(2, ahoraIso), m(3, ayer, "auto"), m(4, ahoraIso)];   // id 3 is a notice stamped «yesterday» after today's line
const nodos = chatNodos(S);
const dias = nodos.filter((n) => n.className === "cb-dia").map((n) => n.textContent);
return { dias, total: nodos.length };
""")
    assert out["dias"] == ["Ayer", "Hoy"] and out["total"] == 6   # two separators, four lines: no second «Hoy»
