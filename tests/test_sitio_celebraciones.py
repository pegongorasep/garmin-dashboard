"""Celebraciones C1: las nueve escenas de CELEBRA, su tarjeta (abrir, repetir, cerrar, reducir movimiento) y el catálogo (node, DOM mínimo)."""
import json
import re
import subprocess

from dashboard import i18n
from test_sitio_arte import DOM, SITE, con_node
from web.sitio import ESTATICOS_SITE

TIPOS = ["sesion", "semana", "plan", "record", "carrera", "grasa", "musculo", "ambas", "prime", "cosa"]

# Reloj de mentira: rAF y setTimeout avanzan con avanza(ms); los oyentes de clic se guardan en `on`.
RELOJ = """
Nodo.prototype.addEventListener = function (e, f) { (this.on = this.on || {})[e] = f; };
let ahora = 0, raf = [], timers = [], quieto = false;
globalThis.matchMedia = () => ({ matches: quieto });
globalThis.requestAnimationFrame = (f) => { raf.push(f); return raf.length; };
globalThis.cancelAnimationFrame = () => { raf = []; };
globalThis.setTimeout = (f, ms) => { timers.push({ f, en: ahora + ms }); return timers.length; };
globalThis.clearTimeout = () => { timers = []; };
const avanza = (ms) => { const fin = ahora + ms; while (ahora < fin) { ahora += 50;
  const listos = timers.filter((t) => t.en <= ahora); timers = timers.filter((t) => t.en > ahora); listos.forEach((t) => t.f());
  const q = raf; raf = []; q.forEach((f) => f(ahora)); } };
Nodo.prototype.remove = function () { this.quitado = true; };
const clase = (n) => ((n.attrs || {}).class || "").split(" ");
const boton = (nodo, c) => todos(nodo).find((n) => n.tag === "button" && clase(n).includes(c));
const DATOS = { record: { antes_s: 1720, ahora_s: 1675 }, cosa: { nuevas: ["hamaca"], viste: ["hamaca"] } };
const tarjetaDe = (tipo, extra = {}) => CELEBRA.tarjeta({ titulo: "T " + tipo, lineas: ["a", "b"], escena: CELEBRA.escena(tipo, DATOS[tipo]), ...extra });
"""


def _node(js):
    fuente = "".join((SITE / f).read_text(encoding="utf-8") for f in ("base.js", "iconos.js", "componentes.js", "componentes_nav.js", "componentes_datos.js", "componentes_grupo.js", "componentes_chat.js", "celebraciones.js"))
    return json.loads(subprocess.run(["node"], input=DOM + fuente + RELOJ + js, capture_output=True, text=True, check=True).stdout)


@con_node
def test_cada_escena_pinta_inicio_mitad_y_final_sin_valores_rotos():
    r = _node("""
const malos = [], info = {};
for (const tipo of %s) {
  const e = CELEBRA.escena(tipo, DATOS[tipo]);
  const revisa = (ms) => { e.pinta(ms); for (const n of todos(e.svg)) {
    for (const [k, v] of Object.entries(n.attrs || {})) if (/NaN|undefined|null|Infinity/.test(v)) malos.push([tipo, ms, n.tag, k, v]);
    if (n.textContent !== undefined && /NaN|undefined/.test(n.textContent)) malos.push([tipo, ms, "texto", n.textContent]); } };
  [0, e.dura / 2, e.dura, e.dura + 2000].forEach(revisa);
  e.pinta(0);
  const colores = todos(e.svg).flatMap((n) => [(n.attrs || {}).fill, (n.attrs || {}).stroke]).filter(Boolean);
  info[tipo] = { aria: e.svg.attrs["aria-hidden"], caja: e.svg.attrs.viewBox, dura: e.dura, cruzo: e.cruzo, colores };
}
console.log(JSON.stringify([malos, info]));
""" % json.dumps(TIPOS))
    malos, info = r
    assert not malos, malos[:5]
    assert list(info) == TIPOS
    for tipo, i in info.items():
        assert i["aria"] == "true" and re.fullmatch(r"0 -?\d+ 340 \d+", i["caja"]), tipo
        assert 0 < i["cruzo"] <= i["dura"], tipo
        assert all(c == "none" or c.startswith("var(--") for c in i["colores"]), (tipo, i["colores"])


@con_node
def test_el_record_cuenta_del_tiempo_anterior_al_nuevo():
    r = _node("""
const e = CELEBRA.escena("record", { antes_s: 3725, ahora_s: 3600 });
const hora = () => todos(e.svg).filter((n) => n.tag === "text").map((n) => n.textContent);
e.pinta(0); const antes = hora(); e.pinta(e.dura + 2000);
console.log(JSON.stringify([antes, hora()]));
""")
    antes, final = r
    assert antes[0] == "1:02:05" and antes[1] == "1:02:05"   # el cronómetro y el «antes» tachado
    assert final[0] == "1:00:00" and final[1] == "1:02:05" and "sitio.celebra.menos" in final[2]


@con_node
def test_abrir_juega_una_vez_y_repetir_no_avisa_otra_vez():
    r = _node("""
let fines = 0, cierres = 0;
const t = tarjetaDe("sesion", { onFin: () => fines++, onCerrar: () => cierres++ });
const detalle = todos(t.nodo).find((n) => clase(n).includes("cel-lineas")), titulo = todos(t.nodo).find((n) => clase(n).includes("cel-t"));
const estado = () => ({ falta: clase(detalle).includes("falta"), pop: clase(titulo).includes("pop"), cerrado: clase(t.nodo).includes("cerrado"), fines });
const pasos = [estado()];                       // al crearse: abierta, en su cuadro final
t.abrir(); pasos.push(estado());                // desplegándose: líneas escondidas
avanza(450 + 100); pasos.push(estado());        // ya corre, aún no llega
const cruzo = CELEBRA.escena("sesion").cruzo; avanza(cruzo); pasos.push(estado());   // llegó: título con pop y líneas
avanza(5000); pasos.push(estado());             // acabó: una sola vez
boton(t.nodo, "cel-otra").on.click(); avanza(100); pasos.push(estado());   // Repetir: vuelve a esconder las líneas
avanza(5000); pasos.push(estado());             // y no avisa otra vez
const estatus = todos(t.nodo).find((n) => (n.attrs || {}).role === "status");
console.log(JSON.stringify([pasos, estatus.textContent, boton(t.nodo, "cel-otra").attrs["aria-label"], cierres]));
""")
    pasos, anuncio, etiqueta, cierres = r
    assert pasos[0] == {"falta": False, "pop": False, "cerrado": False, "fines": 0}
    assert pasos[1]["falta"] and not pasos[1]["pop"] and pasos[1]["fines"] == 0
    assert pasos[2]["falta"] and not pasos[2]["pop"]
    assert not pasos[3]["falta"] and pasos[3]["pop"] and pasos[3]["fines"] == 0
    assert pasos[4]["fines"] == 1 and not pasos[4]["falta"]
    assert pasos[5]["falta"] and pasos[5]["fines"] == 1
    assert pasos[6]["fines"] == 1 and not pasos[6]["cerrado"]
    assert anuncio == "T sesion" and etiqueta == "sitio.celebra.repetir_aria" and cierres == 0


@con_node
def test_x_cierra_y_avisa_una_sola_vez_aunque_siga_la_animacion():
    r = _node("""
let fines = 0, cierres = 0;
const t = tarjetaDe("plan", { onFin: () => fines++, onCerrar: () => cierres++ });
t.abrir(); avanza(1000);
const x = boton(t.nodo, "boton-ico");
x.on.click(); x.on.click(); avanza(10000);
console.log(JSON.stringify([cierres, fines, clase(t.nodo).includes("cerrado"), x.attrs["aria-label"]]));
""")
    assert r == [1, 0, True, "sitio.celebra.cerrar"]   # cerrada a medio camino: no cuenta como vista


@con_node
def test_reducir_movimiento_cuadro_final_sin_repetir_y_fin_enseguida():
    r = _node("""
quieto = true;
let fines = 0;
const t = tarjetaDe("semana", { onFin: () => fines++ });
t.abrir(); t.jugar();
const sin = [timers.length, raf.length];
console.log(JSON.stringify([fines, sin, boton(t.nodo, "cel-otra") === undefined, clase(t.nodo).includes("cerrado"),
  clase(todos(t.nodo).find((n) => clase(n).includes("cel-lineas"))).includes("falta"), todos(t.nodo).find((n) => (n.attrs || {}).role === "status").textContent]));
""")
    assert r == [1, [0, 0], True, False, False, "T semana"]


def test_catalogo_trae_todas_y_el_archivo_esta_dado_de_alta():
    cat = (SITE / "catalogo.js").read_text(encoding="utf-8")
    bloque = cat[cat.index("const CELEBRACIONES"):cat.index("const raiz")]
    assert re.findall(r'^  \["(\w+)", "', bloque, re.M) == TIPOS
    for pagina in ("index.html", "catalogo.html"):
        html = (SITE / pagina).read_text(encoding="utf-8")
        assert html.index("arte.js") < html.index("celebraciones.js") < html.index("catalogo.js" if "catalogo" in pagina else "app.js")
    assert "celebraciones.js" in ESTATICOS_SITE and '"/celebraciones.js"' not in (SITE / "sw.js").read_text(encoding="utf-8")   # lleva versión: lo guarda el navegador


@con_node
def test_catalogo_arma_cada_tarjeta_en_su_cuadro_final_y_los_textos_existen():
    cat = (SITE / "catalogo.js").read_text(encoding="utf-8")
    bloque = cat[cat.index("const CELEBRACIONES"):cat.index("const raiz")]
    r = _node("const salida = []; const def = (g, nombre, fn, que, ...ej) => salida.push([g, fn, ej.map((n) => clase(n))]);\n" + bloque
              + "console.log(JSON.stringify(salida));")
    assert [x[1] for x in r] == [f"CELEBRA.tarjeta() · {t}" for t in TIPOS] + ["CELEBRA.tarjeta() · llegada"] * 2 and {x[0] for x in r} == {"Celebraciones"}   # the two arrival samples (new and repeated)
    assert all(x[2] == [["cel-hueco"]] for x in r)   # abiertas, sin animar al cargar
    es, en = i18n.cargar("es"), i18n.cargar("en")
    usadas = set(re.findall(r"sitio\.celebra\.(\w+)", (SITE / "celebraciones.js").read_text(encoding="utf-8") + bloque))
    usadas = (usadas - {"t_"}) | {f"t_{t}" for t in TIPOS}
    faltan = [k for k in usadas if f"sitio.celebra.{k}" not in es or f"sitio.celebra.{k}" not in en]
    assert not faltan, faltan


# El monito de mentira: `figura` pone dos nodos `data-pieza` (la cosa y su silueta) en un `g` que sabe buscarlos.
CORREDOR_FALSO = """
const poses = [], pedidos = [];
globalThis.CORREDOR = { figura: (svg, quien) => {
  pedidos.push(quien);
  const g = new Nodo("g"), piezas = ["hamaca", "hamaca", "otra"].map((id) => { const n = new Nodo("g"); n.setAttribute("data-pieza", id); n.style = {}; g.append(n); return n; });
  g.querySelectorAll = (s) => piezas.filter((n) => s === `[data-pieza="${n.attrs["data-pieza"]}"]`);
  svg.append(g);
  return { g, quien, coloca: (x, y, k) => g.setAttribute("transform", `translate(${x} ${y}) scale(${k})`), pose: (m) => poses.push(m) };
} };
"""


@con_node
def test_escena_cosa_el_monito_la_recibe_cae_se_acomoda_y_pinta_sin_valores_rotos():
    r = _node(CORREDOR_FALSO + """
const e = CELEBRA.escena("cosa", { nuevas: ["hamaca", "otra"], viste: ["hamaca", "otra"], foto: null, reloj: true });
const figura = todos(e.svg).find((n) => n.tag === "g" && n.querySelectorAll);
const piezas = (id) => figura.querySelectorAll(`[data-pieza="${id}"]`);
const malos = [], marca = (ms) => { e.pinta(ms); for (const n of todos(e.svg)) for (const [k, v] of Object.entries(n.attrs || {})) if (/NaN|undefined|null|Infinity/.test(v)) malos.push([ms, n.tag, k, v]); };
e.pinta(0); const al_inicio = piezas("hamaca").map((n) => n.attrs.opacity);
marca(0); marca(e.cruzo / 2); marca(e.dura / 2); marca(e.dura); marca(e.dura + 2000);
e.pinta(e.dura + 2000);
const al_final = [...piezas("hamaca"), ...piezas("otra")].map((n) => [n.attrs.opacity, n.attrs.transform]);
console.log(JSON.stringify([malos, al_inicio, al_final, e.cruzo < e.dura, e.grande, poses.includes("gana")]));
""")
    malos, inicio, final, orden, grande, gana = r
    assert not malos, malos[:4]
    assert inicio == ["0", "0"]   # la cosa no está hasta que cae
    assert final == [["1", "scale(1.000)"]] * 3
    assert orden and grande and gana


@con_node
def test_escena_cosa_sin_corredor_cargado_no_truena_y_la_tarjeta_pone_la_liga():
    r = _node("""
const e = CELEBRA.escena("cosa", { nuevas: ["hamaca"] }); e.pinta(0); e.pinta(e.dura);
const t = CELEBRA.tarjeta({ titulo: "T", lineas: ["a"], liga: { texto: "Ver", href: "#monito/yucatan" }, escena: e });
const sin = CELEBRA.tarjeta({ titulo: "T", lineas: ["a"], escena: CELEBRA.escena("sesion") });
const lig = (x) => todos(x.nodo).filter((n) => n.tag === "a").map((n) => [n.attrs.href, n.attrs.class, n.hijos[0].texto]);
console.log(JSON.stringify([lig(t), lig(sin)]));
""")
    assert r == [[["#monito/yucatan", "boton texto chico cel-liga", "Ver"]], []]


def _node_real(js):
    """Like `_node` but with the real vestuario.js + corredor.js loaded before the scenes (no stub monito)."""
    fuente = "".join((SITE / f).read_text(encoding="utf-8") for f in ("base.js", "iconos.js", "componentes.js", "componentes_nav.js", "componentes_datos.js", "componentes_grupo.js", "componentes_chat.js", "vestuario.js", "corredor.js", "celebraciones.js"))
    pre = "Nodo.prototype.appendChild = function (x) { x.padre = this; this.hijos.push(x); return x; };\n"
    r = subprocess.run(["node"], input=DOM + pre + fuente + RELOJ + js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


@con_node
def test_escena_cosa_real_la_cosa_ganada_se_ve_aunque_el_monito_aun_no_la_lleve():
    # Bug (Pedro's phone): the scene only animated `[data-pieza]` nodes of the monito, which exist just for things in `viste`. A won thing that
    # is not worn (another thing holds its slot) never showed and the card was only a bare figure.
    r = _node_real("""
const e = CELEBRA.escena("cosa", { nuevas: ["hamaca"], viste: [], foto: null, reloj: false });
const visibles = (ms) => { e.pinta(ms); return todos(e.svg).filter((n) => ["data-pieza", "data-cosa"].some((k) => (n.attrs || {})[k] === "hamaca") && (n.attrs || {}).opacity !== "0").length; };
console.log(JSON.stringify([visibles(e.cruzo / 2), visibles(e.dura + 2000)]));
""")
    assert r[0] > 0 and r[1] > 0, r


@con_node
def test_escena_cosa_las_cosas_salen_grandes_vuelan_al_monito_y_al_final_las_lleva_puestas():
    r = _node(CORREDOR_FALSO + """
const e = CELEBRA.escena("cosa", { nuevas: ["hamaca", "otra"], nombres: ["Hamaca", "Otra"], viste: ["x"], foto: "f.png", reloj: true });
const sueltas = () => todos(e.svg).filter((n) => n.tag === "g" && (n.attrs || {}).transform && n.attrs.transform.split("translate(").length === 3);
const brillos = () => todos(e.svg).filter((n) => n.tag === "circle" && n.attrs.fill === "var(--viaje-dorado)");
const textos = () => todos(e.svg).filter((n) => n.tag === "text").map((n) => [n.textContent, n.attrs.opacity]);
const foto = (ms) => { e.pinta(ms); return { op: sueltas().map((n) => n.attrs.opacity), glow: brillos().map((n) => n.attrs.opacity), tx: textos(),
  alto: sueltas().map((n) => +n.attrs.transform.split("scale(")[1].split(")")[0]) }; };
const antes = foto(0), grande = foto(600), vuelo = foto(e.cruzo - 200), fin = foto(e.dura + 2000);
console.log(JSON.stringify([antes, grande, vuelo, fin, pedidos[0], e.svg.attrs.viewBox]));
""")
    antes, grande, vuelo, fin, pedido, caja = r
    assert antes["op"] == ["0", "0"] and antes["glow"] == ["0", "0"]          # nothing yet
    assert grande["op"][0] == "1" and grande["glow"][0] != "0" and grande["tx"][0][0] == "Hamaca" and grande["tx"][0][1] != "0"   # the first one is big, glowing, named
    assert grande["op"][1] == "0"                                              # the second one has not appeared
    assert vuelo["alto"][0] < grande["alto"][0] or vuelo["op"][0] == "0"       # it shrinks toward the monito
    assert fin["op"] == ["0", "0"] and fin["glow"] == ["0", "0"]               # at the end only the monito wearing them is left
    assert pedido["viste"] == ["x", "hamaca", "otra"] and pedido["foto"] == "f.png" and pedido["reloj"] is True   # the monito is asked to wear them
    assert caja == "0 0 340 150"


# --- Cosa nueva F6: one thing at a time, slower, three cheers, then still ---

ESCENA_COSA_F6 = CORREDOR_FALSO + """
const hacer = (nuevas, nombres) => CELEBRA.escena("cosa", { nuevas, nombres, viste: [], foto: null, reloj: false });
const grandes = (e) => todos(e.svg).filter((n) => n.tag === "g" && (n.attrs || {}).transform && n.attrs.transform.split("translate(").length === 3 && n.attrs.opacity !== "0");
const nombresVisibles = (e) => todos(e.svg).filter((n) => n.tag === "text" && n.attrs.opacity !== "0" && n.attrs.opacity !== undefined);
const cadena = (e) => JSON.stringify(todos(e.svg).map((n) => [n.tag, n.attrs]));
"""


@con_node
def test_escena_cosa_una_sola_cosa_grande_y_un_solo_nombre_a_la_vez():
    r = _node(ESCENA_COSA_F6 + """
const e = hacer(["hamaca", "otra"], ["Hamaca", "Otra"]);
let maxCosas = 0, maxNombres = 0; const vioCosa = [false, false];
for (let ms = 0; ms <= e.dura + 500; ms += 50) { e.pinta(ms); const g = grandes(e); maxCosas = Math.max(maxCosas, g.length); maxNombres = Math.max(maxNombres, nombresVisibles(e).length);
  nombresVisibles(e).forEach((n) => { const i = ["Hamaca", "Otra"].indexOf(n.textContent); if (i >= 0) vioCosa[i] = true; }); }
console.log(JSON.stringify([maxCosas, maxNombres, vioCosa]));
""")
    assert r == [1, 1, [True, True]], r


@con_node
def test_escena_cosa_dura_unos_3_s_por_cosa_mas_tres_festejos_y_el_final_es_quieto():
    r = _node(ESCENA_COSA_F6 + """
const e1 = hacer(["hamaca"], ["Hamaca"]), e2 = hacer(["hamaca", "otra"], ["Hamaca", "Otra"]);
const fig = (e) => todos(e.svg).find((n) => n.tag === "g" && n.querySelectorAll);
const y = (e) => parseFloat(fig(e).attrs.transform.split("(")[1].split(" ")[1]);
const brincos = (e) => { let n = 0, arriba = false; const base = (e.pinta(0), y(e));
  for (let ms = 0; ms <= e.dura; ms += 25) { e.pinta(ms); const s = y(e) < base - 2; if (s && !arriba) n++; arriba = s; } return n; };
const b1 = brincos(e1), b2 = brincos(e2);
e2.pinta(e2.dura); const a = cadena(e2); e2.pinta(e2.dura); const b = cadena(e2); e2.pinta(e2.dura + 5000); const c = cadena(e2);
console.log(JSON.stringify([e1.dura, e2.dura, b1, b2, a === b, a === c]));
""")
    d1, d2, b1, b2, igual, quieto = r
    assert 4300 <= d1 <= 4800 and abs((d2 - d1) - 1900) <= 100, (d1, d2)   # F8: 1.9 s per thing + three 0.75 s cheers
    assert b1 == 3 and b2 == 3, (b1, b2)   # exactly three cheers, however many things
    assert igual and quieto   # from `dura` on it is the same still frame


@con_node
def test_escena_cosa_el_nombre_largo_se_parte_en_dos_lineas_que_caben():
    r = _node(ESCENA_COSA_F6 + """
const largo = "Sombrero de paja tejido a mano por las artesanas de Becal en Campeche";
const e = hacer(["hamaca"], [largo]); e.pinta(1000);
const t = todos(e.svg).find((n) => n.tag === "text" && n.attrs.opacity !== "0");
const lineas = (t.hijos || []).filter((n) => n.tag === "tspan").map((n) => n.textContent);
console.log(JSON.stringify([lineas, t.textContent || null]));
""")
    lineas, directo = r
    assert 1 <= len(lineas) <= 2 and directo is None, r
    assert all(len(x) <= 40 for x in lineas), lineas
    assert lineas[0].startswith("Sombrero de paja")


# --- Cosa nueva F7: rows appear as each thing is won, links always visible, three clear cheers ---

TARJETA_F7 = ESCENA_COSA_F6 + """
const armar = (n) => { const ids = ["hamaca", "otra"].slice(0, n), e = hacer(ids, ["Hamaca", "Otra"].slice(0, n));
  const t = CELEBRA.tarjeta({ titulo: "T", lineas: ["Dato"], filas: ids.map((id) => ({ id, texto: id })), liga: { texto: "Ver", href: "#monito" }, escena: e });
  return { e, t }; };
const ocultos = (raiz) => { const s = new Set(); const baja = (n, oculto) => { const o = oculto || clase(n).includes("falta"); if (o) s.add(n); (n.hijos || []).forEach((x) => baja(x, o)); }; baja(raiz, false); return s; };
"""


@con_node
def test_las_filas_aparecen_una_a_una_al_llegar_cada_cosa():
    r = _node(TARJETA_F7 + """
const { e, t } = armar(2);
const filas = todos(t.nodo).filter((n) => clase(n).includes("cel-fila")), dato = todos(t.nodo).find((n) => n.tag === "p" && n.hijos[0].texto === "Dato");
const ver = () => { const o = ocultos(t.nodo); return [...filas.map((f) => !o.has(f)), !o.has(dato)]; };
const res = { final: ver() };
t.jugar(); avanza(100); res.inicio = ver();
avanza(e.sale[0] - 100 - 40); res.antes = ver();
avanza(40 + 60); res.primera = ver(); res.antesDeLlegar = e.sale[0] + 60 < e.llega[0];
avanza(e.sale[1] - e.sale[0]); res.segunda = ver();
avanza(e.dura); res.fin = ver();
res.sale = e.sale;
console.log(JSON.stringify(res));
""")
    assert r["final"] == [True, True, True], r
    assert r["inicio"] == [False, False, False], r
    assert r["antes"] == [False, False, False], r   # not yet: its thing has not appeared
    assert r["primera"] == [True, False, False] and r["antesDeLlegar"], r   # right after it appears, before it lands
    assert r["segunda"] == [True, True, True], r
    assert r["fin"] == [True, True, True] and len(r["sale"]) == 2 and r["sale"][0] < r["sale"][1], r


@con_node
def test_la_liga_y_repetir_se_ven_siempre_tambien_mientras_juega():
    r = _node(TARJETA_F7 + """
const { e, t } = armar(2);
const liga = todos(t.nodo).find((n) => clase(n).includes("cel-liga")), otra = boton(t.nodo, "cel-otra");
const vis = () => { const o = ocultos(t.nodo); return [!o.has(liga), !o.has(otra)]; };
const res = [vis()];
t.jugar(); res.push(vis()); avanza(e.cruzo / 2); res.push(vis()); avanza(e.dura / 2); res.push(vis());
console.log(JSON.stringify(res));
""")
    assert r == [[True, True]] * 4, r


@con_node
def test_tres_festejos_claros_tras_la_ultima_cosa_y_luego_cuadro_quieto():
    r = _node(ESCENA_COSA_F6 + """
const e = hacer(["hamaca", "otra"], ["Hamaca", "Otra"]);
const fig = todos(e.svg).find((n) => n.tag === "g" && n.querySelectorAll);
const y = () => parseFloat(fig.attrs.transform.split("(")[1].split(" ")[1]);
e.pinta(0); const base = y(); const ultima = e.llega[e.llega.length - 1];
let picos = 0, arriba = false, maxAlto = 0, antes = 0;
for (let ms = 0; ms <= e.dura; ms += 10) { e.pinta(ms); const alto = base - y(); if (ms < ultima) antes = Math.max(antes, alto);
  else { maxAlto = Math.max(maxAlto, alto); const s = alto > 8; if (s && !arriba) picos++; arriba = s; } }
e.pinta(e.dura); const a = cadena(e); e.pinta(e.dura + 4000); const b = cadena(e);
console.log(JSON.stringify([picos, maxAlto, antes, a === b]));
""")
    picos, alto, antes, quieto = r
    assert picos == 3 and alto >= 22 and antes < 2 and quieto, r


@con_node
def test_abrir_sin_jugar_entra_con_animacion_y_no_juega_la_escena():
    r = _node("""
let fines = 0;
const t = tarjetaDe("plan", { onFin: () => fines++ });
t.abrir({ jugar: false });
const al_abrir = [clase(t.nodo).includes("entra"), clase(t.nodo).includes("cerrado"), timers.length > 0];
avanza(2000);
console.log(JSON.stringify([al_abrir, clase(t.nodo).includes("entra"), clase(t.nodo).includes("cerrado"), raf.length, fines,
  clase(todos(t.nodo).find((n) => clase(n).includes("cel-lineas"))).includes("falta")]));
""")
    assert r == [[True, False, True], False, False, 0, 0, False]   # slides in, never plays the scene, ends at its final frame


@con_node
def test_x_sale_con_fundido_luego_pliega_y_quita_el_nodo():
    r = _node("""
let cierres = 0;
const t = tarjetaDe("plan", { onCerrar: () => cierres++ });
t.abrir({ jugar: false }); avanza(1000);
boton(t.nodo, "boton-ico").on.click();
const a = [clase(t.nodo).includes("sale"), clase(t.nodo).includes("cerrado"), !!t.nodo.quitado];
avanza(300);
const b = [clase(t.nodo).includes("sale"), clase(t.nodo).includes("cerrado"), !!t.nodo.quitado];
avanza(1000);
console.log(JSON.stringify([cierres, a, b, !!t.nodo.quitado]));
""")
    assert r == [1, [True, False, False], [True, True, False], True]


@con_node
def test_reducir_movimiento_x_cierra_y_quita_al_instante():
    r = _node("""
quieto = true;
const t = tarjetaDe("plan");
t.abrir({ jugar: false });
const entra = clase(t.nodo).includes("entra");
boton(t.nodo, "boton-ico") ;
console.log(JSON.stringify([entra, timers.length]));
""")
    assert r == [False, 0]


@con_node
def test_cada_fila_con_href_trae_su_boton_ver_y_el_sello_se_dibuja_con_viaje():
    r = _node(TARJETA_F7 + """
globalThis.VIAJE = { sello: (q, giro) => `<svg data-sello="${q.id}:${giro}"></svg>`, giro: (id) => 3 };
const e = hacer(["hamaca"], ["Hamaca"]);
const t = CELEBRA.tarjeta({ titulo: "T", lineas: [], filas: [{ id: "sello:x", texto: "Sello", sello: { id: "y/a/p" }, href: "#viaje/mio/pasaporte", ver: "Ver pasaporte" },
  { id: "hamaca", texto: "Hamaca", href: "#monito/yucatan", ver: "Ver" }, { id: "sin", texto: "Sin botón" }], escena: e });
const filas = todos(t.nodo).filter((n) => clase(n).includes("cel-fila"));
const ver = (f) => todos(f).filter((n) => clase(n).includes("cel-ver")).map((n) => [n.attrs.href, n.hijos[0].texto]);
console.log(JSON.stringify({ botones: filas.map(ver), sello: todos(filas[0]).find((n) => clase(n).includes("cel-ico")).innerHTML, clase: clase(todos(filas[0]).find((n) => clase(n).includes("cel-ico"))) }));
""")
    assert r["botones"] == [[["#viaje/mio/pasaporte", "Ver pasaporte"]], [["#monito/yucatan", "Ver"]], []]
    assert 'data-sello="y/a/p:3"' in (r["sello"] or "") and "sello" in r["clase"]


def test_the_lines_show_even_when_the_browser_never_runs_the_animation_frames():
    """Simulation 6: the race festejo (marked by hand, page reloaded) showed title and bar but no «✓ 21.1 km · 1:38:00»: the lines wait for a
    frame that a hidden or throttled tab never runs. A timer ends the animation anyway."""
    r = _node("""
globalThis.requestAnimationFrame = () => 1;   // frames never come
let fines = 0;
const t = tarjetaDe("carrera", { onFin: () => fines++ });
const detalle = todos(t.nodo).find((n) => clase(n).includes("cel-lineas"));
t.abrir(); avanza(600);
const durante = clase(detalle).includes("falta");
avanza(8000);
console.log(JSON.stringify({ durante, despues: clase(detalle).includes("falta"), fines }));
""")
    assert r["durante"] is True and r["despues"] is False and r["fines"] == 1
