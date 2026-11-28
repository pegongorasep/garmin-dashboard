"""Celebraciones C2 (teléfono): lo nuevo, el título y las líneas, y cuándo sale la tarjeta de Hoy (node, DOM mínimo)."""
import json
import re
import subprocess

from dashboard import i18n
from test_sitio_arte import DOM, SITE, con_node
from test_sitio_celebraciones import RELOJ

# El teléfono: almacenamiento (que puede fallar), Hoy y la app como nodos, la vista que se repinta y los textos con sus variables.
TELEFONO = """
class Almacen { getItem(k) { if (globalThis.falla.leer) throw new Error("no"); return k in this ? this[k] : null; }
  setItem(k, v) { if (globalThis.falla.guardar) throw new Error("no"); this[k] = String(v); } removeItem(k) { delete this[k]; } }
globalThis.falla = { leer: false, guardar: false };
globalThis.localStorage = new Almacen();
Object.defineProperty(Nodo.prototype, "isConnected", { get() { return !!this.padre; } });
Nodo.prototype.prepend = function (n) { n.padre = this; this.hijos.unshift(n); };
Nodo.prototype.replaceWith = function (n) { const i = this.padre.hijos.indexOf(this); this.padre.hijos[i] = n; n.padre = this.padre; this.padre = null; };
const hoyNodo = new Nodo("div"), appNodo = new Nodo("div");
hoyNodo.hidden = false; appNodo.hidden = false;
const $ = (id) => ({ "vista-hoy": hoyNodo, app: appNodo })[id];
let llave = 7;
const ui = () => ({ primer_inicio: llave === null ? {} : { barras: { llave } } });
let nid = 0;   // temporizadores con su id (el reloj de RELOJ borra todos al cancelar uno)
globalThis.setTimeout = (f, ms) => { timers.push({ f, en: ahora + ms, id: ++nid }); return nid; };
globalThis.clearTimeout = (id) => { timers = timers.filter((t) => t.id !== id); };
T = (k, v) => k.replace("sitio.celebra.", "") + (v ? JSON.stringify(v) : "");
document.hidden = false;
const textos = (nodo) => todos(nodo).filter((n) => ["h2", "p"].includes(n.tag) && !clase(n).includes("sr")).map((n) => (n.hijos || []).map((x) => x.texto).join(""));
const repintar = (d) => { hoyNodo.hijos.forEach((n) => { n.padre = null; }); hoyNodo.hijos = []; hoyNodo.append(new Nodo("section")); CELEBRA_HOY.pintar(d); };
const guardado = () => { const v = localStorage.getItem("celebrado-7"); return v === null ? null : JSON.parse(v); };
const ses = (id, fecha = "2026-11-25", nombre = "Fácil", minutos = 30) => ({ id, tipo: "sesion", fecha, nombre, minutos });
const sem = (inicio, cubre, extra = {}) => ({ id: `semana:${inicio}`, tipo: "semana", fecha: "2026-11-25", inicio, sesiones: cubre.length, minutos: 90, pasada: false, cubre, ...extra });
const datos = (...hoy) => ({ generado: "2026-11-25T18:00-06:00", celebraciones: { hoy, cuerpo: null } });
const primera = () => { repintar(datos()); };   // un teléfono que ya conoce esta cuenta: registro vacío
const tarjetas = () => hoyNodo.hijos.filter((n) => clase(n).includes("cel-hueco"));
"""


def _node(js):
    fuente = "".join((SITE / f).read_text(encoding="utf-8") for f in ("base.js", "iconos.js", "componentes.js", "celebraciones.js", "celebra_hoy.js"))
    r = subprocess.run(["node", "-e", DOM + fuente + RELOJ + TELEFONO + js], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    return json.loads(r.stdout)


# --- lógica pura ---

@con_node
def test_lo_nuevo_el_titulo_y_las_lineas():
    r = _node("""
const c = (...x) => { const r = CELEBRA_HOY.contenido(x); return r && { escena: r.escena, titulo: r.titulo, lineas: r.lineas, ids: Object.keys(r.marcas) }; };
const s1 = ses("sesion:2026-11-25:0"), s2 = ses("sesion:2026-11-24:0", "2026-11-24", "Larga", 65), vieja = ses("sesion:2026-11-22:0", "2026-11-22", "Z2", 40);
const w = sem("2026-11-23", ["sesion:2026-11-24:0", "sesion:2026-11-25:0"]), wp = sem("2026-11-16", ["sesion:2026-11-22:0"], { pasada: true });
console.log(JSON.stringify([c(), c(s1), c(s2, s1), c(w, s2, s1), c(wp, s1), c(wp, w), c(s2)].concat([CELEBRA_HOY.nuevas([s1, w], { "sesion:2026-11-25:0": "2026-11-25" }).map((x) => x.id)])));
""")
    nada, una, dos, semana, pasada_mas_sesion, dos_semanas, otra, nuevas = r
    assert nada is None
    assert una == {"escena": "sesion", "titulo": "t_sesion", "lineas": ['l_hecha{"nombre":"Fácil","min":30}'], "ids": ["sesion:2026-11-25:0"]}
    assert dos["titulo"] == 't_sesiones{"n":2}' and dos["lineas"] == ['l_hecha{"nombre":"Larga","min":65}', 'l_hecha{"nombre":"Fácil","min":30}']
    # la semana cubre sus sesiones: no se repiten como línea, pero sí se anotan
    assert semana["escena"] == "semana" and semana["titulo"] == "t_semana" and semana["lineas"] == ['l_cumpliste{"n":2}']
    assert semana["ids"] == ["semana:2026-11-23", "sesion:2026-11-24:0", "sesion:2026-11-25:0"]
    # semana pasada + sesión de otra semana: esa sí va como línea
    assert pasada_mas_sesion["titulo"] == "t_semana_pasada" and pasada_mas_sesion["lineas"] == ['l_cumpliste_uno{"n":1}', 'l_hecha{"nombre":"Fácil","min":30}']
    assert dos_semanas["titulo"] == "t_semana_pasada" and dos_semanas["lineas"][1:] == ["t_semana"]
    assert otra["titulo"] == "t_sesion"
    assert nuevas == ["semana:2026-11-23"]


@con_node
def test_poda_a_21_dias_y_las_marcas_llevan_las_sesiones_cubiertas():
    r = _node("""
const p = CELEBRA_HOY.podar({ a: "2026-11-04", b: "2026-11-03", c: "2026-11-25" }, "2026-11-25");
console.log(JSON.stringify([p, CELEBRA_HOY.marcas([{ id: "semana:x", fecha: "2026-11-25", cubre: ["s1", "s2"] }, { id: "s3", fecha: "2026-11-24" }])]));
""")
    assert r[0] == {"a": "2026-11-04", "c": "2026-11-25"}
    assert r[1] == {"semana:x": "2026-11-25", "s1": "2026-11-25", "s2": "2026-11-25", "s3": "2026-11-24"}


# --- el teléfono ---

@con_node
def test_primera_vez_solo_anota_y_la_siguiente_celebra_una_vez():
    r = _node("""
const hoy = [ses("sesion:2026-11-25:0")];
repintar(datos(...hoy)); avanza(3000);
const primeraVez = [tarjetas().length, guardado()];
repintar(datos(...hoy)); avanza(3000);   // ya conocido: nada
const conocido = tarjetas().length;
repintar(datos(...hoy, ses("sesion:2026-11-25:1", "2026-11-25", "Larga", 60)));
avanza(900); const antes = tarjetas().length; avanza(200);
const pos = hoyNodo.hijos.indexOf(tarjetas()[0]), sin_fin = guardado().hoy;
avanza(6000);
console.log(JSON.stringify([primeraVez, conocido, antes, tarjetas().length, pos, textos(tarjetas()[0]).slice(0, 2), sin_fin, guardado().hoy]));
""")
    primera, conocido, antes, despues, pos, textos, sin_fin, con_fin = r
    assert primera == [0, {"hoy": {"sesion:2026-11-25:0": "2026-11-25"}}] and conocido == 0
    assert antes == 0 and despues == 1 and pos == 0   # espera ~1 s y entra arriba de todo
    assert textos == ['t_sesion', 'l_hecha{"nombre":"Larga","min":60}']
    assert "sesion:2026-11-25:1" not in sin_fin and "sesion:2026-11-25:1" in con_fin   # se anota al terminar, no antes


@con_node
def test_repintar_o_cambiar_de_pestana_conserva_el_nodo_sin_reanimar():
    r = _node("""
primera();
repintar(datos(ses("sesion:2026-11-25:0")));
avanza(1100); const nodo = tarjetas()[0];
avanza(6000);                                      // terminó
const marcas = () => [raf.length, timers.length];
const reposo = [];
repintar(datos(ses("sesion:2026-11-25:0")));       // ya anotada: nada nuevo, y la tarjeta vuelve
reposo.push(tarjetas()[0] === nodo, marcas());
hoyNodo.hidden = true; CELEBRA_HOY.revisar(); hoyNodo.hidden = false; CELEBRA_HOY.revisar();   // otra pestaña y de regreso
repintar(datos(ses("sesion:2026-11-25:0")));
avanza(3000);
reposo.push(tarjetas()[0] === nodo, tarjetas().length, hoyNodo.hijos.indexOf(nodo), clase(nodo).includes("cerrado"), marcas());
console.log(JSON.stringify(reposo));
""")
    assert r == [True, [0, 0], True, 1, 0, False, [0, 0]]


@con_node
def test_x_anota_y_no_vuelve_y_un_registro_nuevo_no_la_repite():
    r = _node("""
primera();
repintar(datos(ses("sesion:2026-11-25:0")));
avanza(1100); boton(tarjetas()[0], "boton-ico").on.click();
const anotado = guardado().hoy, cerrada = clase(tarjetas()[0]).includes("cerrado");
repintar(datos(ses("sesion:2026-11-25:0"))); avanza(3000);   // la cerrada no vuelve a salir
console.log(JSON.stringify([anotado, cerrada, tarjetas().length]));
""")
    assert r == [{"sesion:2026-11-25:0": "2026-11-25"}, True, 0]


@con_node
def test_salir_antes_del_fin_sigue_al_volver_y_si_se_recarga_vuelve_a_salir():
    r = _node("""
const fuente = %s;
const hoy = [ses("sesion:2026-11-25:0")];
primera();
repintar(datos(...hoy)); avanza(1100); avanza(500);   // a medias
document.hidden = true; CELEBRA_HOY.revisar(); avanza(200);
const a_medias = guardado().hoy;
document.hidden = false; CELEBRA_HOY.revisar(); avanza(6000);
const terminada = guardado().hoy;
// recarga: otro teléfono con la misma memoria pero la animación sin terminar
localStorage.setItem("celebrado-7", JSON.stringify({ hoy: {} }));
const otro = (0, eval)(fuente + ";CELEBRA_HOY");
hoyNodo.hijos = []; otro.pintar(datos(...hoy)); avanza(1100);
console.log(JSON.stringify([a_medias, terminada, tarjetas().length]));
""" % json.dumps((SITE / "celebra_hoy.js").read_text(encoding="utf-8")))
    a_medias, terminada, tarjetas = r
    assert a_medias == {} and terminada == {"sesion:2026-11-25:0": "2026-11-25"} and tarjetas == 1


@con_node
def test_hoy_escondido_espera_a_que_se_vea_y_cambiar_de_pestana_en_la_espera_no_rompe():
    r = _node("""
primera();
hoyNodo.hidden = true;
repintar(datos(ses("sesion:2026-11-25:0")));     // abrió en otra vista
avanza(5000); const escondido = tarjetas().length;
hoyNodo.hidden = false; CELEBRA_HOY.revisar(); avanza(500);
hoyNodo.hidden = true; CELEBRA_HOY.revisar(); avanza(3000);   // se fue durante la espera de 1 s
const se_fue = tarjetas().length;
hoyNodo.hidden = false; CELEBRA_HOY.revisar(); avanza(1100);
console.log(JSON.stringify([escondido, se_fue, tarjetas().length]));
""")
    assert r == [0, 0, 1]


@con_node
def test_algo_nuevo_tras_sincronizar_cambia_el_contenido_y_anima_de_nuevo_contando_solo_lo_nuevo():
    r = _node("""
primera();
repintar(datos(ses("sesion:2026-11-25:0"))); avanza(1100); avanza(6000);
const primera_tarjeta = tarjetas()[0];
repintar(datos(ses("sesion:2026-11-25:0"), ses("sesion:2026-11-25:1", "2026-11-25", "Larga", 60)));   // llegó otra
avanza(500); const mismo_a_los_500 = tarjetas()[0] === primera_tarjeta;
avanza(700);
const t = tarjetas();
console.log(JSON.stringify([mismo_a_los_500, t.length, t[0] === primera_tarjeta, textos(t[0]).slice(0, 2), clase(t[0]).includes("cerrado")]));
avanza(6000);
""")
    assert r == [True, 1, False, ["t_sesion", 'l_hecha{"nombre":"Larga","min":60}'], False]


@con_node
def test_x_durante_la_espera_de_un_cambio_no_rompe_y_la_nueva_sale_arriba():
    r = _node("""
primera();
repintar(datos(ses("sesion:2026-11-25:0"))); avanza(1100); avanza(600);   // la primera corre
const vieja = tarjetas()[0];
repintar(datos(ses("sesion:2026-11-25:0"), ses("sesion:2026-11-25:1", "2026-11-25", "Larga", 60)));
boton(vieja, "boton-ico").on.click();            // ✕ durante la espera
avanza(1200); avanza(6000);
console.log(JSON.stringify([tarjetas().length, hoyNodo.hijos.indexOf(tarjetas()[0]), tarjetas()[1] === vieja, clase(vieja).includes("cerrado"), Object.keys(guardado().hoy).sort()]));
""")
    assert r == [2, 0, True, True, ["sesion:2026-11-25:0", "sesion:2026-11-25:1"]]


@con_node
def test_una_semana_anota_tambien_sus_sesiones_y_no_se_repiten_al_recargar():
    r = _node("""
const ids = ["sesion:2026-11-24:0", "sesion:2026-11-25:0"];
primera();
const hoy = [sem("2026-11-23", ids), ses(ids[0], "2026-11-24"), ses(ids[1])];
repintar(datos(...hoy)); avanza(1100); const titulo = textos(tarjetas()[0]); avanza(7000);
const anotado = Object.keys(guardado().hoy).sort();
repintar(datos(...hoy)); avanza(3000);
console.log(JSON.stringify([titulo, anotado, tarjetas().length, textos(tarjetas()[0]).length]));
""")
    assert r[0][:2] == ["t_semana", 'l_cumpliste{"n":2}'] and r[1] == ["semana:2026-11-23", "sesion:2026-11-24:0", "sesion:2026-11-25:0"] and r[2] == 1


@con_node
def test_sin_llave_sin_almacenamiento_o_con_registro_roto_no_celebra_ni_rompe():
    r = _node("""
const hoy = [ses("sesion:2026-11-25:0")], res = [];
llave = null; repintar(datos(...hoy)); avanza(3000); res.push(tarjetas().length, Object.keys(localStorage));   // coach: sin llave
llave = 7; falla.leer = true; repintar(datos(...hoy)); avanza(3000); res.push(tarjetas().length);
falla.leer = false; falla.guardar = true; repintar(datos(...hoy)); avanza(3000); res.push(tarjetas().length, guardado());
falla.guardar = false; localStorage.setItem("celebrado-7", "{"); repintar(datos(...hoy)); avanza(3000); res.push(tarjetas().length, guardado());   // roto: primera vez
repintar({ generado: "2026-11-25T18:00-06:00" }); res.push(tarjetas().length);   // datos viejos, sin la clave
console.log(JSON.stringify(res));
""")
    assert r == [0, [], 0, 0, None, 0, {"hoy": {"sesion:2026-11-25:0": "2026-11-25"}}, 0]


@con_node
def test_limpia_las_llaves_de_la_animacion_anterior_y_poda_lo_viejo():
    r = _node("""
localStorage.setItem("semana-vista-7", "{}"); localStorage.setItem("semana-vista-9", "{}"); localStorage.setItem("pasos-7", "3");
localStorage.setItem("celebrado-7", JSON.stringify({ hoy: { viejo: "2026-10-01", reciente: "2026-11-20" } }));
repintar(datos(ses("sesion:2026-11-25:0"))); avanza(1100); avanza(6000);
console.log(JSON.stringify([Object.keys(localStorage).sort(), guardado().hoy]));
""")
    assert r[0] == ["celebrado-7", "pasos-7"] and r[1] == {"reciente": "2026-11-20", "sesion:2026-11-25:0": "2026-11-25"}


@con_node
def test_textos_nuevos_y_lo_anterior_ya_no_esta():
    es, en = i18n.cargar("es"), i18n.cargar("en")
    codigo = (SITE / "celebra_hoy.js").read_text(encoding="utf-8")
    usadas = set(re.findall(r"sitio\.celebra\.\w+", codigo))
    assert {"sitio.celebra.t_sesiones", "sitio.celebra.t_semana_pasada", "sitio.celebra.l_cumpliste_uno"} <= usadas
    assert not [k for k in usadas if k not in es or k not in en]
    for ruta in ("app.js", "componentes.js", "componentes.css", "catalogo.js"):
        texto = (SITE / ruta).read_text(encoding="utf-8")
        assert not re.search(r"sesionCumplida|semanaVista|semana-vista|animar\.logro|logro:|logro-onda|logro-marca|logroDemo", texto), ruta
    assert "unaVez" in (SITE / "componentes.js").read_text(encoding="utf-8")
