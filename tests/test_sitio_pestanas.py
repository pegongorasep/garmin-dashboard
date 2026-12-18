"""Viajes | Entreno: quién ve Viajes (nunca el coach) y los estados vacíos de Plan y Grupos (sitio con node y stubs)."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

SITE = Path(__file__).resolve().parent.parent / "site"
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="sin node")


def _trozo(archivo, desde, hasta="\n}\n"):
    src = (SITE / archivo).read_text(encoding="utf-8")
    i = src.index(desde)
    return src[i:src.index(hasta, i) + len(hasta)]


def _node(js):
    return json.loads(subprocess.run(["node"], input=js, capture_output=True, text=True, check=True).stdout)


def _viajes(datos, atributos=None):
    """Lo que dicen `conViajes`, `hayEntreno` y `planEntreno` (vista_sencillo.js) con ese data.json (None = aún no llega) y esos atributos de <main>."""
    js = """
const datos=%s, atributos=%s; const $=()=>({dataset: atributos});
%s
console.log(JSON.stringify({viajes: conViajes(), entreno: hayEntreno(), plan: planEntreno()}));
""" % (json.dumps(datos), json.dumps(atributos), _trozo("vista_sencillo.js", "/** ¿La persona ve Viajes?", "\n\n"))
    return _node(js)


def test_con_viajes_en_la_web_propia_antes_y_despues_del_data_json():
    assert _viajes(None, {"grupos": "0"}) == {"viajes": True, "entreno": False, "plan": True}   # solo <main data-grupos>: sin barra hasta saber si hay Entreno
    assert _viajes(None, {"grupos": "0", "entreno": "1"}) == {"viajes": True, "entreno": True, "plan": True}
    assert _viajes({"ui": {"entreno": True, "entreno_plan": False}}) == {"viajes": True, "entreno": True, "plan": False}
    assert _viajes({"ui": {"entreno": False, "entreno_plan": False}}) == {"viajes": True, "entreno": False, "plan": False}


def test_el_coach_y_el_build_local_no_tienen_viajes_solo_entreno_completo():
    assert _viajes(None, {}) == {"viajes": False, "entreno": True, "plan": True}   # coach o build local antes de data.json
    assert _viajes({"ui": {"coach": {"nombre": "Ana"}}}) == {"viajes": False, "entreno": True, "plan": True}
    assert _viajes({"ui": {"coach": {"nombre": "Ana"}, "entreno": True}}) == {"viajes": False, "entreno": True, "plan": True}
    assert _viajes({"ui": {"grupos": 0}}) == {"viajes": False, "entreno": True, "plan": True}   # build local estático


def test_grupos_sin_ningun_grupo_no_pide_nada():
    fuente = "".join(_trozo("vista_grupo.js", f) for f in
                     ("function juntosRevisar(", "function precargarGrupo(", "function pintarSinGrupos(", "async function cargarGrupo("))
    js = """
const T=(k)=>k; const pedidos=[]; const nGrupos=()=>0; let grupoTurno=0; const grupoCache={lista:null,grupos:{},vuelo:null};
const grupoGet=(u)=>{pedidos.push(u);return Promise.resolve({})}; const grupoBajar=grupoGet; const juntosVisto=()=>pedidos.push("visto");
const caja={hijos:null,replaceChildren(...x){this.hijos=x}}; const $=()=>caja;
const ui=()=>({vacios:{grupos:{crear:"/grupos/nuevo",invitar:"/grupos"}}});
const DS={tarjeta:(o,...x)=>({o,x}),estadoVacio:(o)=>o}; const ARTE={personas:(o)=>o};
%s
juntosRevisar(); precargarGrupo(); cargarGrupo(null).then(()=>cargarGrupo("3")).then(()=>console.log(JSON.stringify({pedidos,vacio:caja.hijos[0].x[0]})));
""" % fuente
    r = _node(js)
    assert r["pedidos"] == []
    assert r["vacio"]["titulo"] == "sitio.gr.sin_t" and r["vacio"]["texto"] == "sitio.gr.sin_x"
    assert r["vacio"]["accion"] == {"texto": "sitio.gr.sin_acc", "href": "/grupos/nuevo"}
    assert r["vacio"]["arte"] == {"libres": True} and r["vacio"]["unaVez"] == "grupos"


@pytest.mark.parametrize("ui,href", [({"vacios": {"grupos": {"invitar": "/grupos/7"}}}, "/grupos/7"), ({}, "/grupos")])
def test_feed_vacio_lleva_a_la_liga_que_dice_python(ui, href):
    js = """
const T=(k)=>k; const h=()=>({}); const feedCache={items:[],listo:true,siguiente:null}; const ui=()=>(%s);
let veces=0; const DS={tarjeta:(o,x)=>x,estadoVacio:(o)=>o,animar:{unaVez(){veces++}}}; const ARTE={personas:()=>"personas"}; let hijos; const sec={dataset:{},replaceChildren(...x){hijos=x}};
%s
pintarFeed(sec); const suelta=veces; sec.isConnected=true; pintarFeed(sec); console.log(JSON.stringify({...hijos[1], veces:[suelta,veces]}));
""" % (json.dumps(ui), _trozo("vista_grupo.js", "function pintarFeed("))
    r = _node(js)
    assert r["veces"] == [0, 1]   # una sección suelta no gasta la animación del estado vacío viejo
    assert r["titulo"] == "sitio.gr.feed_vacio_t" and r["accion"] == {"texto": "sitio.gr.feed_vacio_acc", "href": href}
    assert r["arte"] == "personas" and r["unaVez"] == "grupos"


@pytest.mark.parametrize("plan,texto,accion", [
    ({"estado": "sin_plan", "armar": "/a/3/plan/nuevo"}, "sitio.sl.sin_plan_x", {"texto": "sitio.sl.armar", "href": "/a/3/plan/nuevo"}),
    ({"estado": "esperando", "armar": "/plan/nuevo"}, "sitio.sl.sin_plan_espera", {"texto": "sitio.sync.espera", "deshabilitado": True}),
    ({"estado": "sin_plan", "armar": None}, "sitio.sl.sin_plan_x", None),
    ({"estado": "esperando", "armar": None}, "sitio.sl.sin_plan_espera", None),
    (None, "sitio.sl.sin_plan_x", None),   # sin la clave nueva (build local): sin botón
])
def test_plan_vacio(plan, texto, accion):
    js = """
const T=(k)=>k; const ui=()=>(%s); const deCoach=()=>(ui().coach?"coach_":""); const DS={tarjeta:(o,...x)=>({o,x}),estadoVacio:(o)=>o}; const ARTE={anillo:(o)=>o};
%s
console.log(JSON.stringify(planVacio()));
""" % (json.dumps({"vacios": {"plan": plan}} if plan else {}), _trozo("vista_plan.js", "function planVacio("))
    r = _node(js)
    assert "titulo" not in r["o"]   # el título va una sola vez: el del estado vacío
    assert r["x"][0]["titulo"] == "sitio.sl.sin_plan_t" and r["x"][0]["texto"] == texto and r["x"][0]["accion"] == accion
    espera = (plan or {}).get("estado") == "esperando"   # esperando: se repite; sin plan: entra una vez
    assert r["x"][0]["arte"] == {"espera": espera} and r["x"][0]["espera"] is espera and r["x"][0]["unaVez"] == (None if espera else "plan")


def test_textos_de_los_estados_vacios_para_el_coach():
    """Las claves de coach se arman al vuelo: aquí se revisa que existan todas en los dos idiomas."""
    claves = ["sitio.sl.coach_armar", *(f"sitio.sl.sin_plan_coach_{x}" for x in ("t", "x", "espera")),
              *(f"sitio.prog.{e}_coach_{x}" for e in ("sin_garmin", "esperando", "sin_corridas") for x in ("t", "x"))]
    for idioma in ("es", "en"):
        textos = json.loads((SITE / "i18n" / f"{idioma}.json").read_text(encoding="utf-8"))
        assert [c for c in claves if c not in textos] == []


TODAS = {"recordatorio_corrida": {"url": "/actividad/nueva"}, "plan_url": "/plan/acciones", "propuesta_url": "/plan/propuesta.json",
         "plan_acciones": [{"texto": "viaje", "url": "/plan/acciones#viaje"}, {"texto": "enfermo", "url": "/plan/acciones#enfermo"}]}


@pytest.mark.parametrize("ui,csrf,forma,textos", [
    (TODAS, "c", "despliega", ["sitio.recordatorio_corrida", "viaje", "enfermo", "sitio.plan.ajustar", "sitio.plan.rr_boton"]),
    ({**TODAS, "recordatorio_corrida": None, "propuesta_url": None}, "c", "despliega", ["viaje", "enfermo", "sitio.plan.ajustar"]),
    (TODAS, None, "despliega", ["sitio.recordatorio_corrida", "viaje", "enfermo", "sitio.plan.ajustar"]),   # sin CSRF no hay repetir
    ({"recordatorio_corrida": {"url": "/r"}}, None, "directa", ["sitio.recordatorio_corrida"]),
    ({"plan_acciones": []}, None, None, None),   # build local: nada que cambiar
])
def test_cambiar_algo_junta_las_opciones_del_plan(ui, csrf, forma, textos):
    fuente = _trozo("app.js", "function botonCorrida(") + _trozo("vista_plan.js", "function cambiarAlgo(") + _trozo("vista_plan.js", "const botonRepetirRetomar", ";\n")
    r = _node("""
const T=(k)=>k; const ui=()=>(%s); const $=()=>({dataset:{csrf:%s}}); let cambiarAbierto=false; const h=(t,a,...x)=>({directa:x});
const DS={boton:(t)=>t, botonDespliega:(o,...x)=>({despliega:x, o:[o.texto,o.abierto]})};
%s
console.log(JSON.stringify(cambiarAlgo()));
""" % (json.dumps(ui), json.dumps(csrf), fuente))
    if forma is None:
        assert r is None
        return
    assert r[forma] == textos
    if forma == "despliega":
        assert r["o"] == ["sitio.plan.cambiar", False]   # nace cerrado: el plan se ve de inmediato


def test_boton_despliega_abre_cierra_y_esc_regresa_al_boton():
    from test_sitio_arte import _node as con_dom
    r = con_dom("""
Nodo.prototype.append = function (...x) { this.hijos.push(...x); };
Nodo.prototype.focus = function () { this.enfocado = true; };
Nodo.prototype.getAttribute = function (k) { return this.attrs[k] ?? null; };
Nodo.prototype.addEventListener = function (e, f) { (this.al = this.al || {})[e] = f; };
const cambios = [];
const c = DS.botonDespliega({ texto: "Cambiar", onAlternar: (on) => cambios.push(on) }, DS.boton("a", { href: "/a" }));
const [btn, panel] = c.hijos, ver = () => [btn.attrs["aria-expanded"], !!panel.hidden];
const out = { controla: btn.attrs["aria-controls"] === panel.attrs.id, tipo: [btn.tag, btn.attrs.type], inicial: [btn.attrs["aria-expanded"], "hidden" in panel.attrs] };
panel.hidden = true;
btn.al.click(); out.abierto = ver();
c.al.keydown({ key: "Escape" }); out.esc = [...ver(), !!btn.enfocado];
btn.al.click(); btn.al.click(); out.cerrado = ver(); out.cambios = cambios;
console.log(JSON.stringify(out));
""")
    assert r["controla"] and r["tipo"] == ["button", "button"] and r["inicial"] == ["false", True]
    assert r["abierto"] == ["true", False] and r["esc"] == ["false", True, True] and r["cerrado"] == ["false", True]
    assert r["cambios"] == [True, False, True, False]
