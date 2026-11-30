"""El coach en la página de su atleta, que trae el token CSRF (node, stubs): repetir o retomar va a /a/<id>/ y lo que es de la
cuenta propia (el «Entendido» de los avisos) no se activa."""
import json

from test_sitio_arte import SITE, _node, con_node


def _trozo(archivo, desde, hasta="\n}\n"):
    src = (SITE / archivo).read_text(encoding="utf-8")
    i = src.index(desde)
    return src[i:src.index(hasta, i) + len(hasta)]


@con_node
def test_aviso_sin_entendido_para_el_coach_aunque_haya_token():
    js = """
let coach = null; const ui = () => ({ coach, avisos: { zonas: "ab12" } });
const $ = () => ({ dataset: { csrf: "c" } }); const repintarVistas = () => {};
DS.aviso = (p) => !!p.onEntendido;
%s
const propio = avisoCerrable("zonas", {}); coach = { nombre: "Ana" };
console.log(JSON.stringify([propio, avisoCerrable("zonas", {})]));
""" % _trozo("app.js", "function avisoCerrable(")
    assert _node(js) == [True, False]


@con_node
def test_repetir_del_coach_pide_la_vista_previa_y_aplica_en_la_ruta_del_atleta():
    fuente = _trozo("vista_plan.js", "function abrirRepetirRetomar(") + _trozo("vista_plan.js", "const botonRepetirRetomar", ";\n")
    js = """
const datos = { plan: { semana_actual: 3 } };
const ui = () => ({ coach: { nombre: "Ana" }, propuesta_url: "/a/7/plan/propuesta.json", retomar_opciones: [],
  repetir_esta: { semana: 3, sigue: 4 }, repetir_pasada: { semana: 2, sigue: 3 } });
const $ = () => ({ dataset: { csrf: "tok" } }); const tarjetaPlan = () => null; const seleccionNueva = () => null;
let botones = [], recargas = 0; const pedidos = [];
DS.boton = (texto, o) => { const b = { texto, ...o }; botones.push(b); return b; };
DS.dialogo = () => ({ querySelector: () => ({ replaceChildren() {} }), addEventListener() {}, showModal() {}, close() {}, remove() {} });
document.body = { append() {} }; globalThis.location = { reload: () => recargas++ };
globalThis.fetch = async (url, o) => { pedidos.push([url, o && o.method || "GET", o && o.body ? Object.fromEntries(o.body) : null]);
  return { ok: true, json: async () => ({ plan: {}, info: {}, aplicar: { url: "/a/7/plan/repetir", semana: null } }) }; };
%s
(async () => {
  const espera = () => new Promise((r) => setTimeout(r, 0));
  botonRepetirRetomar().onclick();
  const pasada = botones.some((b) => b.texto === "sitio.plan.rr_pasada");
  botones.find((b) => b.texto === "sitio.plan.rr_repetir").onclick(); await espera();
  botones.find((b) => b.texto === "sitio.plan.rr_aplicar").onclick(); await espera();
  console.log(JSON.stringify({ pedidos, recargas, pasada }));
})();
""" % fuente
    r = _node(js)
    assert r["recargas"] == 1 and r["pasada"], json.dumps(r)
    assert r["pedidos"] == [["/a/7/plan/propuesta.json?accion=repetir", "GET", None], ["/a/7/plan/repetir", "POST", {"csrf": "tok"}]]
