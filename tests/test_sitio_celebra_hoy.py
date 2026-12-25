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
const hoyNodo = new Nodo("div"), appNodo = new Nodo("div"), progNodo = new Nodo("div"), cuerpoNodo = new Nodo("div"), viajeNodo = new Nodo("div");
hoyNodo.hidden = false; appNodo.hidden = false; progNodo.hidden = false; cuerpoNodo.hidden = false; viajeNodo.hidden = false;
const $ = (id) => ({ "vista-hoy": hoyNodo, app: appNodo, "vista-progreso": progNodo, "prog-cuerpo": cuerpoNodo, "vista-viaje": viajeNodo })[id];
let llave = 7, uiViajes = {};
const ui = () => ({ primer_inicio: llave === null ? {} : { barras: { llave } }, ...uiViajes });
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
const rec = (fecha, tipo, extra = {}) => ({ id: `inbody:${fecha}`, fecha, tipo, superado: false, datos: { pgc_antes: 18.9, pgc: 17.6, mme_antes: 35.4, mme: 36.1, mejora: tipo, ...extra } });
const datosC = (cuerpo, ...hoy) => ({ generado: "2026-11-25T18:00-06:00", celebraciones: { hoy, cuerpo } });
const repintarCuerpo = (d) => { cuerpoNodo.hijos.forEach((n) => { n.padre = null; }); cuerpoNodo.hijos = []; cuerpoNodo.append(new Nodo("section")); CELEBRA_HOY.pintarCuerpo(d); };
const tarjetasC = () => cuerpoNodo.hijos.filter((n) => clase(n).includes("cel-hueco"));
const tarjetas = () => hoyNodo.hijos.filter((n) => clase(n).includes("cel-hueco"));
const repintarViajes = () => { viajeNodo.hijos.forEach((n) => { n.padre = null; }); viajeNodo.hijos = []; viajeNodo.append(new Nodo("section")); CELEBRA_HOY.pintarViajes(); };
const tarjetasV = () => viajeNodo.hijos.filter((n) => clase(n).includes("cel-hueco"));
const paso = (cosa, extra = {}) => ({ cosa, nombre: "Hamaca " + cosa, dato: "Dato " + cosa, lugar: "Valladolid", nuevo: true, ...extra });
"""


def _node(js):
    fuente = "".join((SITE / f).read_text(encoding="utf-8") for f in ("base.js", "iconos.js", "componentes.js", "componentes_nav.js", "componentes_datos.js", "componentes_grupo.js", "componentes_chat.js", "celebraciones.js", "celebra_hoy.js"))
    r = subprocess.run(["node"], input=DOM + fuente + RELOJ + TELEFONO + js, capture_output=True, text=True)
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
def test_prioridad_y_escena_con_plan_carrera_y_record():
    r = _node("""
const c = (...x) => { const r = CELEBRA_HOY.contenido(x); return r && { escena: r.escena, titulo: r.titulo, lineas: r.lineas, ids: Object.keys(r.marcas), datos: r.datos && r.datos.id }; };
const plan = { id: "plan:p", tipo: "plan", fecha: "2026-11-25", semanas: 12, hechas: 30, total: 36 };
const carrera = { id: "carrera:2026-11-25:0", tipo: "carrera", fecha: "2026-11-25", km: 10, tiempo_s: 3000 };
const r10 = { id: "record:10000:2026-11-25", tipo: "record", fecha: "2026-11-25", nombre: "10K", antes_s: 3100, ahora_s: 3000 };
const r1 = { id: "record:1000:2026-11-25", tipo: "record", fecha: "2026-11-25", nombre: "1 km", antes_s: 330, ahora_s: 318 };
const s1 = ses("sesion:2026-11-25:0"), w = sem("2026-11-23", ["sesion:2026-11-25:0"]), s2 = ses("sesion:2026-11-24:0", "2026-11-24", "Larga", 65);
console.log(JSON.stringify([c(plan, carrera, w, r10, r1, s1, s2), c(r10, r1, s1), c(carrera, s1), c(w, r1, s1), c(r1), c(plan), c(s1, s2)]));
""")
    todo, records, carrera, semana_record, solo_record, solo_plan, sesiones = r
    assert todo["escena"] == "plan" and todo["titulo"] == "t_plan" and todo["datos"] == "plan:p"
    assert todo["lineas"] == ['l_plan{"semanas":12,"hechas":30,"total":36}', 'l_carrera{"km":"10","tiempo":"50:00"}', "t_semana",
                              't_record{"dist":"10K"}', 't_record{"dist":"1 km"}', 'l_hecha{"nombre":"Larga","min":65}']   # la sesión de la semana no se repite
    assert todo["ids"][:3] == ["plan:p", "carrera:2026-11-25:0", "semana:2026-11-23"] and "sesion:2026-11-25:0" in todo["ids"]
    assert records["escena"] == "record" and records["titulo"] == 't_record{"dist":"10K"}' and records["datos"] == "record:10000:2026-11-25"
    assert records["lineas"] == ['l_tiempo{"tiempo":"50:00"}', 'l_antes{"tiempo":"51:40"}', 't_record{"dist":"1 km"}', 'l_hecha{"nombre":"Fácil","min":30}']
    assert carrera["escena"] == "carrera" and carrera["titulo"] == "t_carrera" and carrera["lineas"][1] == 'l_hecha{"nombre":"Fácil","min":30}'   # la corrida de la carrera puede salir como sesión
    assert semana_record["escena"] == "semana" and semana_record["lineas"] == ['l_cumpliste_uno{"n":1}', 't_record{"dist":"1 km"}']
    assert solo_record["lineas"] == ['l_tiempo{"tiempo":"5:18"}', 'l_antes{"tiempo":"5:30"}'] and solo_plan["escena"] == "plan"
    assert sesiones["titulo"] == 't_sesiones{"n":2}'


@con_node
def test_record_pinta_la_escena_con_sus_tiempos_y_plan_y_carrera_se_anotan():
    r = _node("""
primera();
repintar(datos({ id: "plan:p", tipo: "plan", fecha: "2026-11-25", semanas: 4, hechas: 9, total: 12 },
               { id: "record:1000:2026-11-25", tipo: "record", fecha: "2026-11-25", nombre: "1 km", antes_s: 330, ahora_s: 318 }));
avanza(1100);
const antes = guardado().hoy;
avanza(8000);
console.log(JSON.stringify([tarjetas().length, textos(hoyNodo).slice(0, 1), antes, guardado().hoy]));
""")
    n, titulo, antes, despues = r
    assert n == 1 and titulo == ["t_plan"] and antes == {}
    assert sorted(despues) == ["plan:p", "record:1000:2026-11-25"]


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
    assert primera == [0, {"hoy": {"sesion:2026-11-25:0": "2026-11-25"}, "cuerpo": ""}] and conocido == 0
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
avanza(1100); boton(tarjetas()[0], "boton-ico").on.click(); avanza(300);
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
    assert r == [0, [], 0, 0, None, 0, {"hoy": {"sesion:2026-11-25:0": "2026-11-25"}, "cuerpo": ""}, 0]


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
    assert "unaVez" in "".join((SITE / f"componentes{part}.js").read_text(encoding="utf-8") for part in ("", "_nav", "_datos", "_grupo", "_chat"))


# --- InBody en Cuerpo ---

@con_node
def test_titulo_y_lineas_de_inbody_prime_antes_que_mejora():
    r = _node("""
const c = (x) => { const r = CELEBRA_HOY.contenidoCuerpo(x); return r && { escena: r.escena, titulo: r.titulo, lineas: r.lineas, marcas: r.marcas }; };
const d = { pgc_antes: 18.9, pgc: 17.6, mme_antes: 35.4, mme: 36.1, prime_pgc: 17.2, prime_mme: 35.9 };
console.log(JSON.stringify([c(rec("2026-11-20", "grasa")), c(rec("2026-11-20", "musculo")), c(rec("2026-11-20", "ambas")),
  c({ ...rec("2026-11-20", "prime", { ...d, mejora: "ambas" }), superado: true }), c({ ...rec("2026-11-20", "prime", { ...d, mejora: null }), superado: false }),
  c(rec("2026-11-20", null)), c(null)]));
""")
    grasa, musculo, ambas, superado, alcanzado, sin, nada = r
    assert grasa["titulo"] == "t_grasa" and grasa["lineas"] == ['l_grasa{"antes":"18.9","ahora":"17.6"}'] and grasa["marcas"] == {"inbody:2026-11-20": "2026-11-20"}
    assert musculo["titulo"] == "t_musculo" and musculo["lineas"] == ['l_musculo{"antes":"35.4","ahora":"36.1"}']
    assert ambas["titulo"] == "t_ambas" and len(ambas["lineas"]) == 2
    assert superado["escena"] == "prime" and superado["titulo"] == "t_prime"
    assert superado["lineas"] == ['l_prime{"ahora":"17.6"}', 'l_prime_antes{"antes":"17.2"}', 'l_grasa{"antes":"18.9","ahora":"17.6"}',
                                  'l_musculo{"antes":"35.4","ahora":"36.1"}']   # prime primero, la mejora como línea
    assert alcanzado["titulo"] == "t_prime_alcanzado" and len(alcanzado["lineas"]) == 2
    assert sin is None and nada is None


@con_node
def test_inbody_nuevo_sale_al_ver_cuerpo_una_vez_y_se_anota_al_terminar():
    r = _node("""
localStorage.setItem("celebrado-7", JSON.stringify({ hoy: {}, cuerpo: "2026-11-01" }));
const d = datosC(rec("2026-11-20", "grasa"));
repintarCuerpo(d); avanza(900); const antes = tarjetasC().length; avanza(200);
const nodo = tarjetasC()[0], pos = cuerpoNodo.hijos.indexOf(nodo), sin_fin = guardado().cuerpo;
avanza(6000);
const con_fin = guardado().cuerpo;
repintarCuerpo(d); avanza(3000);   // repintar: mismo nodo, sin animar
console.log(JSON.stringify([antes, pos, textos(nodo).slice(0, 2), sin_fin, con_fin, tarjetasC()[0] === nodo, tarjetasC().length, raf.length, timers.length, guardado().hoy]));
""")
    assert r == [0, 0, ["t_grasa", 'l_grasa{"antes":"18.9","ahora":"17.6"}'], "2026-11-01", "2026-11-20", True, 1, 0, 0, {}]


@con_node
def test_inbody_x_anota_viejo_o_sin_mejora_no_celebra_y_sin_llave_nada():
    r = _node("""
localStorage.setItem("celebrado-7", JSON.stringify({ hoy: {}, cuerpo: "2026-11-10" }));
repintarCuerpo(datosC(rec("2026-11-05", "grasa"))); avanza(3000); const vieja = [tarjetasC().length, guardado().cuerpo];   // capturó una vieja
repintarCuerpo(datosC(rec("2026-11-20", null))); avanza(3000); const sin = [tarjetasC().length, guardado().cuerpo];       // medición nueva sin mejora: solo anota
repintarCuerpo(datosC(rec("2026-11-22", "musculo"))); avanza(1100); boton(tarjetasC()[0], "boton-ico").on.click(); avanza(300);
const x = [guardado().cuerpo, clase(tarjetasC()[0]).includes("cerrado")];
repintarCuerpo(datosC(rec("2026-11-22", "musculo"))); avanza(3000);
llave = null; localStorage.removeItem("celebrado-7"); repintarCuerpo(datosC(rec("2026-11-30", "grasa"))); avanza(3000);
console.log(JSON.stringify([vieja, sin, x, tarjetasC().length, Object.keys(localStorage)]));
""")
    assert r == [[0, "2026-11-10"], [0, "2026-11-20"], ["2026-11-22", True], 0, []]


@con_node
def test_inbody_primera_vez_solo_anota_con_registro_de_c2_sin_cuerpo_o_sin_registro():
    r = _node("""
const res = [];
localStorage.setItem("celebrado-7", JSON.stringify({ hoy: { a: "2026-11-25" } }));   // lo que guardó C2: sin `cuerpo`
repintarCuerpo(datosC(rec("2026-11-20", "grasa"))); avanza(3000); res.push(tarjetasC().length, guardado());
repintarCuerpo(datosC(rec("2026-11-24", "grasa"))); avanza(1100); avanza(6000); res.push(tarjetasC().length);   // la siguiente sí
localStorage.removeItem("celebrado-7");                                  // abrió directo en Cuerpo
repintarCuerpo(datosC(rec("2026-11-20", "grasa"))); avanza(3000); res.push(tarjetasC().length, guardado());
repintar(datos(ses("sesion:2026-11-25:0"))); avanza(3000); res.push(tarjetas().length, guardado());   // y luego Hoy: primera vez de Hoy
console.log(JSON.stringify(res));
""")
    assert r == [0, {"hoy": {"a": "2026-11-25"}, "cuerpo": "2026-11-20"}, 1, 0, {"cuerpo": "2026-11-20"}, 0,
                 {"cuerpo": "2026-11-20", "hoy": {"sesion:2026-11-25:0": "2026-11-25"}}]


@con_node
def test_hoy_anota_inbody_la_primera_vez_pero_no_adelanta_lo_que_cuerpo_aun_no_vio():
    r = _node("""
const res = [];
localStorage.setItem("celebrado-7", JSON.stringify({ hoy: {} }));   // registro de C2, abre Hoy
repintar(datosC(rec("2026-11-20", "grasa"))); res.push(guardado().cuerpo);
repintar(datosC(rec("2026-11-24", "grasa"))); avanza(3000); res.push(guardado().cuerpo, tarjetas().length);   // Hoy no celebra InBody ni lo anota
repintarCuerpo(datosC(rec("2026-11-24", "grasa"))); avanza(1100); res.push(tarjetasC().length);   // al volver a Cuerpo (tras registrar y recargar), sale
localStorage.removeItem("celebrado-7"); repintar(datosC(null)); res.push(guardado().cuerpo);   // sin InBody: "" (cualquier medición será nueva)
repintarCuerpo(datosC(rec("2026-11-24", "ambas"))); avanza(1100); res.push(tarjetasC().length);
console.log(JSON.stringify(res));
""")
    assert r == ["2026-11-20", "2026-11-20", 0, 1, "", 1]


@con_node
def test_cuerpo_escondido_espera_y_solo_una_tarjeta_por_carga_la_de_cuerpo_espera_tras_la_de_hoy():
    r = _node("""
localStorage.setItem("celebrado-7", JSON.stringify({ hoy: {}, cuerpo: "2026-11-01" }));
cuerpoNodo.hidden = true;                                         // Corridas a la vista
const d = datosC(rec("2026-11-20", "grasa"), ses("sesion:2026-11-25:0"));
repintar(d); repintarCuerpo(d); avanza(1100);
const solo_hoy = [tarjetas().length, tarjetasC().length];
cuerpoNodo.hidden = false; CELEBRA_HOY.revisar(); avanza(1100);
console.log(JSON.stringify([solo_hoy, tarjetas().length, tarjetasC().length]));
""")
    assert r == [[1, 0], 1, 0]   # one card per page load: Cuerpo's waits behind Hoy's (the card says «1 más»)


# --- «¡Ganaste!» en Viajes ---

@con_node
def test_viajes_el_contenido_una_o_varias_cosas_grupo_premio_y_lo_ya_visto():
    r = _node("""
const it = (p, extra = {}) => ({ paso: p, zona: "yucatan", fuente: { viste: ["a"], foto: null, reloj: false }, ...extra });
const c = (items, vistos, llegadas) => { const r = CELEBRA_HOY.contenidoViajes(items, vistos, llegadas); return r && { escena: r.escena, titulo: r.titulo, lineas: r.lineas, filas: r.filas, liga: r.liga, marcas: r.marcas, datos: r.datos }; };
const premio = { cosa: "premio_yucatan_baile1", titulo: "Baile 1", dato: "Bailaste", zona: "holanda", nuevo: true };
console.log(JSON.stringify([
  c([]), c([it(paso("a", { nuevo: undefined }))]),                                // nada / no `nuevo`
  c([it(paso("a"))]),                                                              // una, personal
  c([it(paso("a"), { grupo: "Los del domingo" })]),                                // una, de un grupo
  c([it(paso("a")), it(paso("b"), { grupo: "G" }), it(paso("a"), { grupo: "H" }), it(paso("c", { lugar: "Tizimín" })), it(paso("d"))]),   // varias y repetida
  c([it(paso("a")), it(paso("b"))], { a: 1 }), c([it(paso("a"))], { a: 1 }),         // ya vista
  c([it(premio, { zona: "yucatan" })]),                                            // premio: su titulo y su zona, sin lugar
]));
""")
    nada, no_nuevo, una, grupo, varias, filtrada, vista, premio = r
    assert nada is None and no_nuevo is None and vista is None
    assert una == {"escena": "cosa", "titulo": 't_cosa{"nombre":"Hamaca a"}', "lineas": ["Dato a"], "filas": [{"id": "a", "texto": "Hamaca a · Valladolid", "href": "#monito/yucatan", "ver": "ver"}],
                   "marcas": {"a": 1},
                   "datos": {"nuevas": ["a"], "nombres": ["Hamaca a"], "viste": ["a"], "foto": None, "reloj": False}}
    assert [f["texto"] for f in grupo["filas"]] == ["Hamaca a · Valladolid · Los del domingo"] and grupo["lineas"] == ["Dato a"]
    assert varias["titulo"] == 't_cosas{"n":4}' and varias["marcas"] == {"a": 1, "b": 1, "c": 1, "d": 1} and varias["datos"]["nuevas"] == ["a", "b", "c", "d"]
    assert varias["lineas"] == [] and len(varias["filas"]) == 4   # the dato only with one thing; the title's N is the rows listed
    assert [f["texto"] for f in varias["filas"]] == ["Hamaca a · Valladolid", "Hamaca b · Valladolid · G", "Hamaca c · Tizimín", "Hamaca d · Valladolid"]   # one row per thing (a repeated one once)
    assert varias["datos"]["nombres"] == ["Hamaca a", "Hamaca b", "Hamaca c", "Hamaca d"]
    assert filtrada["titulo"] == 't_cosa{"nombre":"Hamaca b"}' and filtrada["marcas"] == {"b": 1}
    assert premio["titulo"] == 't_cosa{"nombre":"Baile 1"}' and premio["lineas"] == ["Bailaste"] and premio["filas"] == [{"id": "premio_yucatan_baile1", "texto": "Baile 1", "href": "#monito/holanda", "ver": "ver"}]


@con_node
def test_viajes_junta_tu_viaje_y_los_grupos_con_el_monito_de_quien_mira():
    r = _node("""
const u = { viaje: { zona: "yucatan", viste: ["x"], foto: "f.png", reloj: true, paso: paso("a") },
  viajes_grupo: [{ grupo: "G1", zona: "holanda", paso: paso("b"), corredores: [{ yo: false, viste: ["no"] }, { yo: true, viste: ["si"], foto: null, reloj: false }] }, { grupo: "G2", zona: "holanda" }] };
console.log(JSON.stringify(CELEBRA_HOY.pasosViajes(u)));
""")
    assert r == [{"paso": {"cosa": "a", "nombre": "Hamaca a", "dato": "Dato a", "lugar": "Valladolid", "nuevo": True}, "zona": "yucatan", "fuente": {"viste": ["x"], "foto": "f.png", "reloj": True}},
                 {"paso": {"cosa": "b", "nombre": "Hamaca b", "dato": "Dato b", "lugar": "Valladolid", "nuevo": True}, "grupo": "G1", "zona": "holanda", "fuente": {"viste": ["si"], "foto": None, "reloj": False}}]


@con_node
def test_viajes_el_monito_del_grupo_es_el_primero_como_lo_manda_python():
    # ui.viajes_grupo[].corredores comes without `yo` (web/viaje_grupo._corredores_hoy): the viewer is the first one
    r = _node("""
const u = { viajes_grupo: [{ grupo: "G1", zona: "camino_primitivo", paso: paso("b"), corredores: [{ foto: "yo.png", reloj: true, viste: ["baston"] }, { foto: "otro.png", viste: ["no"] }] }] };
console.log(JSON.stringify(CELEBRA_HOY.pasosViajes(u)[0].fuente));
""")
    assert r == {"viste": ["baston"], "foto": "yo.png", "reloj": True}


@con_node
def test_viajes_sale_arriba_una_vez_por_telefono_y_cosa_y_sin_llave_no_sale():
    r = _node("""
const res = [];
uiViajes = { viaje: { zona: "yucatan", paso: paso("a") }, viajes_grupo: [{ grupo: "G", zona: "yucatan", paso: paso("b"), corredores: [] }] };
repintarViajes(); res.push(tarjetasV().length); avanza(1100);
const t = tarjetasV(); res.push(t.length, viajeNodo.hijos.indexOf(t[0]), textos(t[0]).slice(0, 2));
avanza(7000); res.push(guardado().viajes && 1);                     // the animation alone does not mark a series as seen
boton(t[0], "cel-sig").on.click(); res.push(guardado().viajes);       // its last page does
repintarViajes(); res.push(tarjetasV()[0] === t[0], viajeNodo.hijos.indexOf(tarjetasV()[0]));   // se repinta Viajes: la tarjeta vuelve arriba, la misma
boton(t[0], "boton-ico").on.click(); repintarViajes(); avanza(3000); res.push(tarjetasV().length);   // cerrada: no vuelve
// otra cosa nueva después: sale solo ella
uiViajes.viaje.paso = paso("c"); repintarViajes(); avanza(1100); const otra = tarjetasV()[0];
res.push(otra !== t[0], textos(otra)[0]); boton(otra, "boton-ico").on.click(); res.push(Object.keys(guardado().viajes).sort(), guardado().hoy);
// otro teléfono (sin lo visto) y sin llave
localStorage.removeItem("celebrado-7"); viajeNodo.hijos = []; repintarViajes(); avanza(1100); res.push(tarjetasV().length);
llave = null; viajeNodo.hijos = []; repintarViajes(); avanza(3000); res.push(tarjetasV().length);
console.log(JSON.stringify(res));
""")
    assert r[:4] == [0, 1, 0, ['t_cosas{"n":2}']]   # two things: no dato line
    assert r[4] is None and r[5] == {"a": 1, "b": 1} and r[6:8] == [True, 0] and r[8] == 0
    assert r[9] is True and r[10] == 't_cosa{"nombre":"Hamaca c"}' and r[11] == ["a", "b", "c"] and r[12] is None
    assert r[13] == 1 and r[14] == 0


@con_node
def test_viajes_espera_a_que_cargue_el_monito_no_sale_en_otra_vista_y_conserva_el_registro_viejo():
    r = _node("""
const res = [];
let listo; globalThis.cargarViajeHoy = () => new Promise((f) => { listo = f; });
uiViajes = { viaje: { zona: "yucatan", paso: paso("a") } };
localStorage.setItem("celebrado-7", JSON.stringify({ hoy: { x: "2026-11-20" }, cuerpo: "2026-11-01" }));   // un registro de antes, sin `viajes`
repintarViajes(); avanza(3000); res.push(tarjetasV().length);          // aún no cargó el corredor
globalThis.CORREDOR = { figura: () => ({ g: null, coloca() {}, pose() {} }) }; listo();
await Promise.resolve(); await Promise.resolve();
avanza(1100); res.push(tarjetasV().length);
avanza(7000);
boton(tarjetasV()[0], "boton-ico").on.click(); res.push(guardado());   // la cierra: solo la ✕ anota (y se conserva el registro viejo)
// en otra vista (el mapa de tu viaje) no sale
viajeNodo.hijos = []; uiViajes.viaje.paso = paso("z"); CELEBRA_HOY.quitarViajes(); avanza(3000); res.push(tarjetasV().length);
// Viajes escondido: espera
viajeNodo.hidden = true; repintarViajes(); avanza(3000); res.push(tarjetasV().length); viajeNodo.hidden = false; CELEBRA_HOY.revisar(); avanza(1100); res.push(tarjetasV().length);
console.log(JSON.stringify(res));
""".replace("const res = [];", "const res = []; (async () => {", 1) + "})();")
    assert r[:2] == [0, 1]
    r[2].pop("viajes_dia")   # the day it played (today's date)
    r[2].pop("viajes_primera")   # the day it first showed (today's date)
    assert r[2] == {"hoy": {"x": "2026-11-20"}, "cuerpo": "2026-11-01", "viajes": {"a": 1}}
    assert r[3:] == [0, 0, 1]


FECHA_FALSA = """
const RealDate = Date; let fechaFalsa = "2026-12-21T10:00:00";
globalThis.Date = class extends RealDate { constructor(...a) { super(...(a.length ? a : [fechaFalsa])); } static now() { return new RealDate(fechaFalsa).getTime(); } };
const jugando = (nodo) => todos(nodo).some((n) => clase(n).includes("falta"));
"""


@con_node
def test_viajes_terminar_la_animacion_la_da_por_vista_y_no_vuelve_en_la_siguiente_carga_pero_sigue_hasta_cerrarla():
    """Simulation 3: «¡Ganaste 2 cosas!» came back after saving a walk because only the ✕ marked it. Seen = it played to the end (or it
    opened already played today); the card stays on this page until the ✕, but a new page load does not bring it again."""
    r = _node(FECHA_FALSA + """
const res = [], fuente = %s;
uiViajes = { viaje: { zona: "yucatan", paso: paso("a") } };
repintarViajes(); avanza(1100); const t = tarjetasV()[0];
res.push((guardado() || {}).viajes || null);                  // still playing: not seen yet
avanza(12000); res.push(guardado().viajes);                    // finished: seen
repintarViajes(); avanza(1100); res.push(tarjetasV()[0] === t);   // painted again on this page: still there until the ✕
const otraCarga = (0, eval)(fuente + ";CELEBRA_HOY");
viajeNodo.hijos = []; viajeNodo.append(new Nodo("section")); otraCarga.pintarViajes(); avanza(3000); res.push(tarjetasV().length);   // new load: not again
console.log(JSON.stringify(res));
""" % json.dumps((SITE / "celebra_hoy.js").read_text(encoding="utf-8")))
    assert r == [None, {"a": 1}, True, 0], r


@con_node
def test_viajes_ya_jugada_hoy_se_da_por_vista_al_abrir():
    r = _node(FECHA_FALSA + """
fechaFalsa = "2026-12-21T09:00:00";
localStorage.setItem("celebrado-7", JSON.stringify({ hoy: {}, viajes_dia: "2026-12-21" }));
uiViajes = { viaje: { zona: "yucatan", paso: paso("a") } };
repintarViajes(); avanza(1100);
console.log(JSON.stringify([tarjetasV().length, guardado().viajes]));
""")
    assert r == [1, {"a": 1}]


@con_node
def test_una_sola_tarjeta_por_carga_las_demas_esperan_tras_un_contador():
    """Simulation 3: four celebrations in one morning, each covering the screen. One opens per page load; the others wait and the card says how many."""
    r = _node("""
const res = [], fuente = %s;
primera();
uiViajes = { viaje: { zona: "yucatan", paso: paso("a") } };
repintar(datos(ses("sesion:2026-11-25:0"))); repintarViajes(); avanza(1100);
res.push(tarjetas().length, tarjetasV().length);                                  // Hoy opened first; Viajes waits
res.push(todos(tarjetas()[0]).filter((n) => clase(n).includes("cel-mas") && !n.hidden).map((n) => n.textContent));   // «mas{"n":1}»
boton(tarjetas()[0], "boton-ico").on.click(); avanza(3000); CELEBRA_HOY.revisar(); avanza(3000);
res.push(tarjetasV().length);                                                      // closing it does not open another one in this load
const otraCarga = (0, eval)(fuente + ";CELEBRA_HOY");
viajeNodo.hijos = []; viajeNodo.append(new Nodo("section")); otraCarga.pintarViajes(); avanza(1100);
res.push(tarjetasV().length);                                                      // the next load shows it
console.log(JSON.stringify(res));
""" % json.dumps((SITE / "celebra_hoy.js").read_text(encoding="utf-8")))
    assert r == [1, 0, ['mas{"n":1}'], 0, 1], r


def _dia(registro, hoy):
    """Opens Viajes once on the fake date `hoy` with the stored `registro`; returns [played, same card on repaint is not replayed, stored day]."""
    return _node(FECHA_FALSA + f"""
fechaFalsa = "{hoy}T09:00:00";
localStorage.setItem("celebrado-7", JSON.stringify({json.dumps(registro)}));
uiViajes = {{ viaje: {{ zona: "yucatan", paso: paso("a") }} }};
repintarViajes(); avanza(1100); const t = tarjetasV()[0], res = [jugando(t)];
avanza(12000); repintarViajes(); avanza(1100); res.push(tarjetasV()[0] === t, jugando(tarjetasV()[0]), guardado().viajes_dia);
console.log(JSON.stringify(res));
""")


@con_node
def test_viajes_la_animacion_juega_la_primera_vez_del_dia_y_luego_aparece_ya_en_su_cuadro_final():
    ayer = {"hoy": {}, "viajes_dia": "2026-12-20"}
    assert _dia(ayer, "2026-12-21") == [True, True, False, "2026-12-21"]                     # first time today: plays; a repaint keeps the same card, still
    assert _dia({"hoy": {}, "viajes_dia": "2026-12-21"}, "2026-12-21")[0] is False          # already played today: it appears at its final frame
    assert _dia({"hoy": {}, "viajes_dia": "2026-12-21"}, "2026-12-22")[0] is True           # next day: plays again
    assert _dia({"hoy": {}}, "2026-12-21")[0] is True                                        # an old record (no viajes_dia) is valid


@con_node
def test_viajes_ya_jugada_hoy_entra_animada_sin_jugar_y_el_repintado_no_la_reanima():
    r = _node(FECHA_FALSA + """
fechaFalsa = "2026-12-21T09:00:00";
localStorage.setItem("celebrado-7", JSON.stringify({ hoy: {}, viajes_dia: "2026-12-21" }));
uiViajes = { viaje: { zona: "yucatan", paso: paso("a") } };
repintarViajes();
let entro = false;
for (let i = 0; i < 40; i++) { if (tarjetasV()[0] && clase(tarjetasV()[0]).includes("entra")) entro = true; avanza(50); }
const t = tarjetasV()[0], res = [entro, clase(t).includes("entra"), jugando(t)];
repintarViajes(); avanza(1100);
res.push(tarjetasV()[0] === t, clase(t).includes("entra"), clase(t).includes("cerrado"));
console.log(JSON.stringify(res));
""")
    assert r == [True, False, False, True, False, False]   # slid in once, not playing; the repaint kept it as is


@con_node
def test_llegada_sin_ver_es_por_llegada_y_no_por_ruta():
    r = _node("""
const ll = (id) => ({ id, ruta_id: "progreso" });
const antes = CELEBRA_HOY.llegadaSinVer(ll("p-progreso-ida-1"));
localStorage.setItem("celebrado-7", JSON.stringify({ viajes: { "p-progreso-ida-1": 1 } }));
const vista = CELEBRA_HOY.llegadaSinVer(ll("p-progreso-ida-1")), repetida = CELEBRA_HOY.llegadaSinVer(ll("p-progreso-ida-2"));
const sin = CELEBRA_HOY.llegadaSinVer(undefined);
globalThis.falla.leer = true; const sinLeer = CELEBRA_HOY.llegadaSinVer(ll("p-progreso-ida-3")); globalThis.falla.leer = false;
llave = null; const sinLlave = CELEBRA_HOY.llegadaSinVer(ll("p-progreso-ida-3"));
console.log(JSON.stringify({ antes, vista, repetida, sin, sinLeer, sinLlave }));
""")
    assert r == {"antes": True, "vista": False, "repetida": True, "sin": False, "sinLeer": False, "sinLlave": False}


LL = """
const sello = (id) => ({ id, ruta: "progreso", nombre: "Progreso", hecho: true });
const ll = (n, extra = {}) => ({ id: `p-progreso-ida-${n}`, ruta: "Progreso", ruta_id: "progreso", sentido: "ida", veces: n, sello: sello("yucatan/progreso/p"), href_pasaporte: "#viaje/mio/pasaporte", premios: [], ...extra });
const el = (l, extra = {}) => ({ llegada: l, fuente: { viste: ["a"], foto: null, reloj: false }, ...extra });
const it = (p) => ({ paso: p, zona: "yucatan", fuente: { viste: [], foto: null, reloj: false } });
"""


@con_node
def test_viajes_la_llegada_titulo_sello_premios_botones_y_repetir():
    r = _node(LL + """
const c = (items, vistos, llegadas) => CELEBRA_HOY.contenidoViajes(items, vistos, llegadas);
const premio = { clave: "baile1", titulo: "Baile 1", href: "#monito/yucatan" };
const prim = c([], {}, [el(ll(1, { premios: [premio] }))]);
const otra = c([], {}, [el(ll(3))]);
const vista = c([], { "p-progreso-ida-1": 1 }, [el(ll(1))]), repetida = c([], { "p-progreso-ida-1": 1 }, [el(ll(2))]);
// the same prize as a «new thing» row (premio_yucatan_baile1) shows once, with the arrival
const igual = c([it({ cosa: "premio_yucatan_baile1", titulo: "Baile 1", dato: "x", zona: "yucatan", nuevo: true })], {}, [el(ll(1, { premios: [premio] }))]);
const cosa = c([it({ cosa: "a", nombre: "Hamaca", dato: "d", lugar: "Valladolid", nuevo: true })], {}, [el(ll(1))]);
const grupo = c([], {}, [el(ll(1), { grupo: "Los del domingo" })]);
console.log(JSON.stringify({ prim, otra: otra.titulo, vista, repetida: repetida.titulo, igual: igual.filas.map((f) => f.id), igualMarcas: Object.keys(igual.marcas).sort(),
  cosa: [cosa.titulo, cosa.filas.map((f) => [f.id, f.href]), cosa.lineas], grupo: grupo.filas[0].texto }));
""")
    p = r["prim"]
    assert p["titulo"] == 't_llegaste{"ruta":"Progreso"}' and p["escena"] == "cosa" and p["lineas"] == []
    assert [(f["id"], f["href"], f["ver"]) for f in p["filas"]] == [("sello:p-progreso-ida-1", "#viaje/mio/pasaporte", "ver_pasaporte"), ("premio_yucatan_baile1", "#monito/yucatan", "ver")]
    assert p["filas"][0]["sello"]["id"] == "yucatan/progreso/p" and p["filas"][0]["texto"] == 'l_sello{"ruta":"Progreso"} · tu_viaje'
    assert sorted(p["marcas"]) == ["p-progreso-ida-1", "premio_yucatan_baile1"] and p["datos"]["nuevas"] == ["premio_yucatan_baile1"]
    assert r["otra"] == 't_otra_vez{"ruta":"Progreso","n":3}' and r["vista"] is None and r["repetida"] == 't_otra_vez{"ruta":"Progreso","n":2}'   # a repeat is a new id: celebrates again
    assert r["igual"] == ["sello:p-progreso-ida-1", "premio_yucatan_baile1"] and r["igualMarcas"] == ["p-progreso-ida-1", "premio_yucatan_baile1"]
    assert r["cosa"] == ['t_llegaste{"ruta":"Progreso"}', [["sello:p-progreso-ida-1", "#viaje/mio/pasaporte"], ["a", "#monito/yucatan"]], []]   # one card: the arrival first
    assert r["grupo"] == 'l_sello{"ruta":"Progreso"} · Los del domingo'


@con_node
def test_viajes_las_llegadas_de_tu_viaje_y_de_cada_grupo_con_el_monito_de_quien_mira():
    r = _node(LL + """
const u = { viaje: { viste: ["x"], foto: "f.png", reloj: true, llegada: ll(1) }, viajes_grupo: [{ grupo: "G1", llegada: ll(2), corredores: [{ viste: ["si"], foto: null }] }, { grupo: "G2" }] };
console.log(JSON.stringify(CELEBRA_HOY.llegadasViajes(u).map((x) => [x.llegada.veces, x.grupo, x.fuente.viste])));
""")
    assert r == [[1, None, ["x"]], [2, "G1", ["si"]]]


@con_node
def test_viajes_la_tarjeta_de_llegada_sale_se_queda_hasta_la_x_y_repetir_la_vuelve_a_sacar():
    r = _node(LL + """
const res = [];
uiViajes = { viaje: { zona: "yucatan", llegada: ll(1) } };
repintarViajes(); avanza(1100); const t = tarjetasV()[0];
res.push(tarjetasV().length, textos(t)[0]);
avanza(9000); res.push(guardado() && guardado().viajes);                   // finishing marks it as seen
repintarViajes(); avanza(1100); res.push(tarjetasV().length);               // still there until the ✕
boton(t, "boton-ico").on.click(); res.push(guardado().viajes);
repintarViajes(); avanza(3000); res.push(tarjetasV().length);               // seen: gone
uiViajes.viaje.llegada = ll(2); repintarViajes(); avanza(1100); res.push(tarjetasV().length, textos(tarjetasV()[0])[0]);   // repeating: again
console.log(JSON.stringify(res));
""")
    assert r[0] == 1 and r[1] == 't_llegaste{"ruta":"Progreso"}' and r[2] == {"p-progreso-ida-1": 1} and r[3] == 1 and r[4] == {"p-progreso-ida-1": 1} and r[5] == 0
    assert r[6] == 1 and r[7] == 't_otra_vez{"ruta":"Progreso","n":2}'


@con_node
def test_group_arrival_title_names_the_group_in_both_languages_keys():
    r = _node(LL + """
const c = (...llegadas) => CELEBRA_HOY.contenidoViajes([], {}, llegadas).titulo;
console.log(JSON.stringify([c(el(ll(1), { grupo: "Las Canché" })), c(el(ll(3), { grupo: "Las Canché" })), c(el(ll(1)))]));
""")
    assert r == ['g_t_llegaste{"ruta":"Progreso","grupo":"Las Canché"}', 'g_t_otra_vez{"ruta":"Progreso","n":3,"grupo":"Las Canché"}',
                 't_llegaste{"ruta":"Progreso"}']
    es, en = i18n.cargar("es"), i18n.cargar("en")
    for k in ("g_t_llegaste", "g_t_otra_vez", "n_de", "siguiente"):
        assert f"sitio.celebra.{k}" in es and f"sitio.celebra.{k}" in en
    assert "{grupo}" in es["sitio.celebra.g_t_llegaste"] and "{grupo}" in en["sitio.celebra.g_t_llegaste"]


@con_node
def test_several_things_won_show_one_at_a_time_with_a_counter():
    r = _node(LL + """
const res = [];
uiViajes = { viaje: { zona: "yucatan", llegada: ll(1), paso: paso("a") }, viajes_grupo: [{ grupo: "Los del parque", zona: "yucatan", llegada: ll(1, { id: "p-progreso-ida-9" }), corredores: [] }] };
repintarViajes(); avanza(1100); const t = tarjetasV()[0];
const filas = () => todos(t).filter((n) => clase(n).includes("cel-fila"));
const visibles = () => filas().filter((n) => !n.hidden).length;
const cuenta = () => todos(t).find((n) => clase(n).includes("cel-cuenta")).textContent;
res.push(filas().length, visibles(), cuenta(), tarjetasV().length);
boton(t, "cel-sig").on.click(); res.push(visibles(), cuenta());
boton(t, "cel-sig").on.click(); res.push(visibles(), cuenta());   // the last page
res.push(!!(guardado() || {}).viajes, clase(t).includes("sale"));
boton(t, "cel-sig").on.click(); avanza(3000); res.push(!!(guardado() || {}).viajes, t.padre === null || clase(t).includes("cerrado"));   // «Siguiente» there closes the card
console.log(JSON.stringify(res));
""")
    assert r == [3, 1, 'n_de{"i":1,"n":3}', 1, 1, 'n_de{"i":2,"n":3}', 1, 'n_de{"i":3,"n":3}', False, False, True, True]


@con_node
def test_sim6_b2_series_is_seen_on_its_last_page_and_stays_with_its_tab():
    """Sim6 B2 #3: leaving halfway keeps the rest; another group's tab does not bring the card along; group prize rows name their group."""
    r = _node(LL + """
const res = [];
uiViajes = { viaje: { zona: "yucatan", llegada: ll(1), paso: paso("a") }, viajes_grupo: [{ grupo: "G", zona: "yucatan", llegada: ll(1, { id: "p-progreso-ida-9" }), corredores: [] }] };
globalThis.repintarTab = (tab) => { viajeNodo.hijos = []; CELEBRA_HOY.pintarViajes(tab); };
repintarTab("tu"); avanza(8000); const t = tarjetasV()[0];
res.push(guardado().viajes === undefined || guardado().viajes === null);   // animation ended, not on the last page: not seen
repintarTab("tu"); avanza(1100); res.push(tarjetasV().length);             // back to Viajes: the series is still there
boton(tarjetasV()[0], "cel-sig").on.click(); boton(tarjetasV()[0], "cel-sig").on.click(); res.push(!!guardado().viajes);   // last page: seen
repintarTab("g1"); avanza(3000); res.push(tarjetasV().length);             // another tab: nothing comes back
console.log(JSON.stringify(res));
""")
    assert r == [True, 1, True, 0]
    d = _node(LL + """
const pr = (clave, href) => ({ clave, titulo: "Desbloquearon: Campeche", href });
const g = (n) => ({ grupo: "G" + n, zona: "yucatan", corredores: [], llegada: ll(1, { id: `g${n}-x-ida-1`, premios: [pr("abre_chichen", `#juntos/${n}/viaje`)] }) });
const u = { viaje: { zona: "yucatan" }, viajes_grupo: [g(1), g(3)] };
const c = CELEBRA_HOY.contenidoViajes([], {}, CELEBRA_HOY.llegadasViajes(u));
console.log(JSON.stringify(c.filas.map((f) => f.texto).filter((x) => x.startsWith("Desbloquearon"))));
""")
    assert d == ["Desbloquearon: Campeche · G1", "Desbloquearon: Campeche · G3"]


@con_node
def test_a_celebration_card_on_screen_hides_the_trip_bubble():
    r = _node("""
const res = [];
res.push(CELEBRA_HOY.hayTarjeta());
uiViajes = { viaje: { zona: "yucatan", paso: paso("a") } };
repintarViajes(); res.push(CELEBRA_HOY.hayTarjeta());                    // pending, about to open
avanza(1100); res.push(CELEBRA_HOY.hayTarjeta());                        // open
boton(tarjetasV()[0], "boton-ico").on.click(); avanza(3000); res.push(CELEBRA_HOY.hayTarjeta());   // closed
console.log(JSON.stringify(res));
""")
    assert r == [False, True, True, False]


FALSE_DATE = """
const RealDate = Date; let fechaFalsa = "%s";
globalThis.Date = class extends RealDate { constructor(...a) { super(...(a.length ? a : [fechaFalsa])); } static now() { return new RealDate(fechaFalsa).getTime(); } };
"""


@con_node
def test_viajes_a_card_nobody_closed_is_dropped_the_next_local_day():
    """G: «Collar de jade» came back every day until the ✕ was tapped; now it shows the first day and is gone the next (a new page load)."""
    corre = "uiViajes = { viaje: { zona: 'yucatan', paso: paso('collar') } }; repintarViajes(); avanza(1100);"
    dia1 = _node(FALSE_DATE % "2026-12-29T10:00:00" + corre + "console.log(JSON.stringify([tarjetasV().length, localStorage.getItem('celebrado-7')]));")
    dia2 = _node(FALSE_DATE % "2026-12-30T08:00:00" + f"localStorage.setItem('celebrado-7', {json.dumps(dia1[1])});" + corre
                 + "uiViajes.viaje.paso = paso('jade'); viajeNodo.hijos = []; repintarViajes(); avanza(1100);"
                 + "console.log(JSON.stringify([tarjetasV().length]));")
    mismo_dia = _node(FALSE_DATE % "2026-12-29T20:00:00" + f"localStorage.setItem('celebrado-7', {json.dumps(dia1[1])});" + corre
                      + "console.log(JSON.stringify([tarjetasV().length]));")
    assert dia1[0] == 1 and mismo_dia == [1]
    assert dia2 == [1]   # next day: «collar» is gone but a different new thing («jade») still shows
    sin_otra = _node(FALSE_DATE % "2026-12-30T08:00:00" + f"localStorage.setItem('celebrado-7', {json.dumps(dia1[1])});" + corre
                     + "console.log(JSON.stringify([tarjetasV().length]));")
    assert sin_otra == [0]


@con_node
def test_viajes_novedades_de_las_semanas_fuera_salen_todas_y_el_titulo_cuenta_las_filas():
    r = _node("""
const premio = { cosa: "premio_yucatan_oro", titulo: "¡Sello de oro de Yucatán!", dato: "x", zona: "yucatan" };
const u = { viaje: { zona: "yucatan", viste: ["x"], paso: paso("a") },
  novedades: [premio, { cosa: "premio_yucatan_mascota", titulo: "¡Ganaste tu mascota!", dato: "y", zona: "yucatan" },
    { cosa: "a", nombre: "Hamaca a", dato: "d", zona: "yucatan" }, { cosa: "b", nombre: "Sombrero", dato: "d", zona: "yucatan" }] };
const c = CELEBRA_HOY.contenidoViajes(CELEBRA_HOY.pasosViajes(u), {}, []);
console.log(JSON.stringify({ titulo: c.titulo, filas: c.filas.map((f) => f.id) }));
""")
    assert r["titulo"].startswith("t_cosas") and '"n":4' in r["titulo"]
    assert r["filas"] == ["a", "premio_yucatan_oro", "premio_yucatan_mascota", "b"]


@con_node
def test_viajes_novedades_say_the_day_earned_and_a_long_absence_is_one_summary_card():
    r = _node("""
const u = { viaje: { zona: "yucatan", viste: ["x"] }, novedades: [
  { cosa: "hamaca", nombre: "Hamaca", dato: "d", zona: "yucatan", cuando: "el 15 de enero" }] };
const una = CELEBRA_HOY.contenidoViajes(CELEBRA_HOY.pasosViajes(u), {}, []);
const resumen = { cosa: "resumen_nuevas", nombre: "Ganaste 7 cosas mientras no estabas", dato: "", zona: "yucatan",
  lista: ["A · el 3 de enero", "B · el 4 de enero"], cosas: ["a", "b"] };
const v = CELEBRA_HOY.contenidoViajes(CELEBRA_HOY.pasosViajes({ viaje: { zona: "yucatan", viste: ["x"] }, novedades: [resumen] }), {}, []);
console.log(JSON.stringify({ una: una.filas[0].texto, titulo: v.titulo, lineas: v.lineas, filas: v.filas.length, nuevas: v.datos.nuevas }));
""")
    assert r["una"] == "Hamaca · el 15 de enero"
    assert r["titulo"] == "Ganaste 7 cosas mientras no estabas" and r["lineas"] == ["A · el 3 de enero", "B · el 4 de enero"]
    assert r["filas"] == 1 and r["nuevas"] == ["a", "b"]


@con_node
def test_two_group_arrivals_at_once_never_pair_one_title_with_the_other_groups_stamp():
    r = _node(LL + """
const dos = CELEBRA_HOY.contenidoViajes([], {}, [el(ll(1), { grupo: "Familia Canul" }), el({ ...ll(1), id: "g2-progreso-ida-1" }, { grupo: "Las del parque" })]);
const ocho = CELEBRA_HOY.contenidoViajes(Array.from({ length: 8 }, (_, i) => it({ cosa: `c${i}`, nombre: `Cosa ${i}`, dato: "d", nuevo: true })), {}, []);
console.log(JSON.stringify({ titulo: dos.titulo, filas: dos.filas.map((f) => f.texto), ocho: [ocho.titulo, ocho.filas.length] }));
""")
    assert r["titulo"] == 't_llegadas{"n":2}' and "Familia Canul" in r["filas"][0] and "Las del parque" in r["filas"][1]
    assert r["ocho"] == ['t_cosas{"n":8}', 8]   # the title count is the number of rows the carousel steps through
    es, en = i18n.cargar("es"), i18n.cargar("en")
    assert "{n}" in es["sitio.celebra.t_llegadas"] and "{n}" in en["sitio.celebra.t_llegadas"]


@con_node
def test_bj12_the_arrival_at_a_goal_is_the_big_festejo_with_a_link_to_the_two_choices():
    r = _node("""
const ll = (extra) => ({ llegada: { id: "p-bc_catavina-ida-1", ruta: "Cataviña", ruta_id: "bc_catavina", sentido: "ida", veces: 1, sello: {}, premios: [], ...extra }, fuente: {} });
const c = (x) => { const r = CELEBRA_HOY.contenidoViajes([], {}, [x]); return { titulo: r.titulo, lineas: r.lineas, liga: r.liga ?? null }; };
console.log(JSON.stringify([c(ll({})), c(ll({ meta: true, href_viaje: "#viaje/mio" })),
  c({ ...ll({ meta: true, href_viaje: "#juntos/3/viaje" }), grupo: "Los Cirios" })]));
""")
    normal, meta, grupo = r
    assert normal["liga"] is None and normal["lineas"] == [] and normal["titulo"].startswith("t_llegaste")
    assert meta["titulo"].startswith("t_meta") and meta["lineas"] == ["meta_linea"] and meta["liga"] == {"texto": "meta_liga", "href": "#viaje/mio"}
    assert grupo["titulo"].startswith("g_t_meta") and grupo["liga"]["href"] == "#juntos/3/viaje"
