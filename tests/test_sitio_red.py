"""base.js: classification of failures and the shared action helper (fetchRed, accion): offline / timeout / server / server message (node, minimal DOM)."""
import json
import subprocess

from test_sitio_arte import SITE, con_node


def _node(js):
    es = (SITE / "i18n" / "es.json").read_text(encoding="utf-8")
    fuente = (SITE / "base.js").read_text(encoding="utf-8")
    pre = """
let ahora = 0;
const toasts = [];
globalThis.document = { body: { append: (e) => toasts.push(e) }, getElementById: () => null, createElement: () => ({ remove() {}, setAttribute(k, v) { this[k] = v; } }), documentElement: {} };
globalThis.navigator = { onLine: true };
"""
    out = subprocess.run(["node"], input=fuente + pre + "TEXTOS = " + es + ";\n" + js, capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@con_node
def test_clasifica_cada_tipo_de_fallo():
    r = _node("""
const c = (x) => clasificarFallo(x);
console.log(JSON.stringify({
  offline: c({ err: new Error("x"), enLinea: false }).tipo,
  timeout: c({ err: Object.assign(new Error("x"), { name: "AbortError" }), enLinea: true }).tipo,
  red: c({ err: new Error("x"), enLinea: true }).tipo,
  servidor: c({ status: 503 }),
  mensaje: c({ status: 400, mensaje: "Código vencido" }),
  generico: c({ status: 404 }).texto,
}));""")
    assert (r["offline"], r["timeout"], r["red"]) == ("offline", "timeout", "red")
    assert r["servidor"]["tipo"] == "servidor" and "503" in r["servidor"]["texto"]
    assert r["mensaje"] == {"tipo": "mensaje", "texto": "Código vencido"}
    assert "404" in r["generico"]


@con_node
def test_fetch_red_corta_por_tiempo_y_sin_internet():
    r = _node("""
(async () => {
  globalThis.fetch = (u, o) => new Promise((ok, no) => o.signal.addEventListener("abort", () => no(Object.assign(new Error("abort"), { name: "AbortError" }))));
  const lento = await fetchRed("/x", {}, 20).catch((e) => e.tipo);
  navigator.onLine = false;
  const sinRed = await fetchRed("/x", {}).catch((e) => e.tipo);
  console.log(JSON.stringify({ lento, sinRed }));
})();""")
    assert r == {"lento": "timeout", "sinRed": "offline"}


@con_node
def test_accion_bloquea_toques_repetidos_y_avisa_el_motivo():
    r = _node("""
(async () => {
  const clases = new Set();
  const boton = { disabled: false, classList: { add: (c) => clases.add(c), remove: (c) => clases.delete(c) }, setAttribute() {}, removeAttribute() {} };
  let llamadas = 0, durante = null;
  const resp = (ok, status, cuerpo) => ({ ok, status, clone() { return this; }, json: async () => cuerpo });
  const lenta = () => new Promise((fin) => setTimeout(() => { llamadas++; durante = [boton.disabled, clases.has("en-espera")]; fin(resp(true, 200, { ok: true })); }, 10));
  const [a, b] = await Promise.all([accion(boton, lenta), accion(boton, lenta)]);
  const mal = await accion(boton, async () => resp(false, 400, { error: "Código vencido" }));
  const caido = await accion(boton, async () => resp(false, 502, {}));
  const sinNada = await accion(boton, async () => { throw Object.assign(new Error("Sin conexión"), { tipo: "offline" }); });
  console.log(JSON.stringify({ llamadas, durante, a: a.ok, b: b.tipo, despues: [boton.disabled, clases.size], mal: mal.texto, caido: caido.tipo, sinNada: sinNada.tipo, avisos: toasts.length }));
})();""")
    assert r["llamadas"] == 1 and r["durante"] == [True, True] and r["a"] is True and r["b"] == "ocupado"
    assert r["despues"] == [False, 0]
    assert r["mal"] == "Código vencido" and r["caido"] == "servidor" and r["sinNada"] == "offline" and r["avisos"] == 3
