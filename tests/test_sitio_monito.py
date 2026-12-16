"""Vestuario V4 en el teléfono: «Mi monito» se pide solo al abrirla, sus entradas (renglón de la tarjeta de Hoy, globito, pasaporte) y que no exista para el coach (node)."""
import json
import re
import subprocess

from test_sitio_arte import SITE, con_node

from web.sitio import ESTATICOS_SITE


def test_vista_monito_se_pide_solo_al_abrirla_y_esta_registrada():
    indice = (SITE / "index.html").read_text(encoding="utf-8")
    assert 'id="dif-vista-monito-js" href="vista_monito.js"' in indice and '<script src="vista_monito.js"' not in indice
    assert 'id="vista-monito"' in indice and "vista_monito.js" in ESTATICOS_SITE
    assert '"monito"' in (SITE / "app.js").read_text(encoding="utf-8").split("const VISTAS")[1].split("\n")[0]
    fuente = (SITE / "vista_monito.js").read_text(encoding="utf-8")
    assert not re.search(r"#[0-9a-fA-F]{6}\b|\brgba?\(", fuente)   # colores solo con tokens
    assert "mm-acc" in fuente   # el lugar de Ponértela / Quitártela (V5) siempre reservado


def test_el_vestuario_completo_y_ver_en_grande_estan_en_el_pasaporte_y_el_globito():
    viaje = (SITE / "viaje.js").read_text(encoding="utf-8")
    assert "sitio.monito.ver_en_grande" in viaje and "#monito/${zona.pais}" in viaje and "sitio.viaje.pas_completo" in viaje
    hoy = (SITE / "viaje_hoy.js").read_text(encoding="utf-8")
    assert "sitio.monito.ver_grande" in hoy and "#monito/${v.zona}" in hoy
    assert hoy.count("anunciar()") >= 3 and "sinMovimiento()" in hoy.split("function sePone")[0]   # con «reducir movimiento» no hay caída ni escondida


@con_node
def test_renglon_de_la_tarjeta_mi_monito_solo_en_la_tuya_y_con_zona():
    app = (SITE / "app.js").read_text(encoding="utf-8")
    trozo = app[app.index("function renglonPie"):app.index("function tarjetaCamino(v")]
    js = """
let coach = false;
const deCoach = () => coach;
const T = (k) => k;
const location = { hash: "" };
const h = (tag, at, ...hijos) => ({ tag, at: at || {}, hijos: hijos.flat() });
""" + trozo + """
const txt = (n) => n.hijos.map((x) => (typeof x === "string" ? x : txt(x))).join("|");
const tuya = renglonPie({ zona: "holanda" }, false), ev = { preventDefault() { this.p = true; }, stopPropagation() { this.s = true; } };
const mi = tuya.hijos[2]; mi.at.onclick(ev);
const salida = { tuya: txt(tuya), clase: tuya.at.class, hash: location.hash, evita: [ev.p, ev.s], rol: mi.at.role };
coach = true; salida.coach = txt(renglonPie({ zona: "holanda" }, false)); coach = false;
salida.grupo = txt(renglonPie({ zona: "holanda", grupo: "Amigos" })); salida.sin_zona = txt(renglonPie({}));
console.log(JSON.stringify(salida));
"""
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    r = json.loads(r.stdout)
    assert r["tuya"] == "sitio.viaje.hoy_mapa_corto|·|sitio.viaje.hoy_monito" and "vr-mapa-dos" in r["clase"]
    assert r["hash"] == "#monito/holanda" and r["evita"] == [True, True] and r["rol"] == "link"   # el toque no pasa a la liga de la tarjeta
    assert r["grupo"] == r["tuya"]   # la tarjeta de grupo trae el mismo renglón, con la zona de su viaje
    assert r["coach"] == r["sin_zona"] == "sitio.viaje.hoy_mapa"   # sin Mi monito en el coach ni sin zona


@con_node
def test_liga_mi_monito_bajo_el_mapa_personal_y_de_grupo():
    viaje = (SITE / "viaje.js").read_text(encoding="utf-8")
    trozo = viaje[viaje.index("const puedeMonito"):viaje.index("function tarjetaViaje(")]
    assert viaje.count("monitoLiga(d)") == 2   # una sola tarjeta (personal y grupo) y un solo lugar: el renglón de la variante
    js = """
let coach = false;
const deCoach = () => coach;
const T = (k) => k;
const h = (tag, at, ...hijos) => ({ tag, at: at || {}, hijos: hijos.flat() });
""" + trozo + """
const f = (d) => { const n = monitoLiga(d); return n ? n.at.href + "|" + n.hijos[0] : null; };
const s = { en_camino: f({ estado: "en_camino", pais: { id: "holanda" } }), llego: f({ estado: "llego", pais: { id: "yucatan" } }),
  sin_ruta: f({ estado: "sin_ruta", pais: { id: "yucatan" } }), previa: f({ estado: "sin_empezar", pais: { id: "yucatan" } }) };
coach = "coach_"; s.coach = f({ estado: "en_camino", pais: { id: "holanda" } });
console.log(JSON.stringify(s));
"""
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    r = json.loads(r.stdout)
    assert r["en_camino"] == "#monito/holanda|sitio.viaje.hoy_monito" and r["llego"] == "#monito/yucatan|sitio.viaje.hoy_monito"
    assert r["sin_ruta"] is None and r["previa"] is None and r["coach"] is None   # sin ruta o en el sitio del coach, nada


def test_la_lista_de_mi_monito_fluye_en_la_pagina_sin_scroll_propio():
    css = (SITE / "styles.css").read_text(encoding="utf-8")
    for clase in (".mm-lista", ".mm-arriba", ".mm-fila"):
        regla = re.search(re.escape(clase) + r" \{([^}]*)\}", css).group(1)
        assert not re.search(r"overflow(-y)?:\s*(auto|scroll)|max-height|position:\s*(sticky|fixed)", regla), clase
    js = (SITE / "vista_monito.js").read_text(encoding="utf-8")
    assert "mm-lista" in js and "maxHeight" not in js and "overflow" not in js
    assert "height: 128px" in css and "min-height: 34px" in css   # la frase y el lugar del botón conservan su altura reservada


def test_tu_monito_abre_un_menu_chico_en_el_mapa_y_la_liga_usa_el_acento():
    viaje = (SITE / "viaje.js").read_text(encoding="utf-8")
    assert "function monitoMio" in viaje and "DS.menuChico(nodo" in viaje and "aria-haspopup" in viaje and "sitio.monito.menu_etq" in viaje
    assert "mio: puedeMonito(d) ? d.pais.id : null" in viaje   # el coach no lo tiene (puedeMonito)
    assert "Math.hypot(ev.clientX - a.x, ev.clientY - a.y) <= 6" in viaje   # arrastrar el mapa no abre el menú
    assert "monito-menu-visto" in viaje and 'v-yo-mas v-pulso' in viaje and "sinMovimiento()" in viaje.split("v-yo-mas v-pulso")[0].split("let visto")[1]
    css = (SITE / "viaje.css").read_text(encoding="utf-8")
    liga = [r for r in css.splitlines() if r.startswith(".v-monito {")][0]
    assert "color: var(--accent)" in liga and "font: 600 13px" in liga
    assert "var(--accent)" in [r for r in css.splitlines() if r.startswith(".v-yo-mas circle")][0]
    grupo = (SITE / "vista_grupo.js").read_text(encoding="utf-8")
    assert "DS.menuChico(l.boton" in grupo and "sitio.monito.menu_bailar" in grupo and "monito-menu-visto" in grupo


def test_menu_chico_es_un_componente_del_sistema_y_esta_en_diseno():
    js = (SITE / "componentes.js").read_text(encoding="utf-8")
    assert "const menuChico" in js and "menuChico," in js and 'role: "menu"' in js and '"Escape"' in js and '"scroll"' in js
    css = (SITE / "componentes.css").read_text(encoding="utf-8")
    regla = [r for r in css.splitlines() if r.startswith(".mchico {")][0]
    assert "position: fixed" in regla and "var(--surface)" in regla
    assert "DS.menuChico(" in (SITE / "catalogo.js").read_text(encoding="utf-8")
