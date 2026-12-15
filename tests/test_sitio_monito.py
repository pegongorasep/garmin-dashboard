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
salida.grupo = txt(renglonPie({ zona: "holanda" }, true)); salida.sin_zona = txt(renglonPie({}, false));
console.log(JSON.stringify(salida));
"""
    r = subprocess.run(["node", "-"], input=js, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr[-1500:]
    r = json.loads(r.stdout)
    assert r["tuya"] == "sitio.viaje.hoy_mapa_corto|·|sitio.viaje.hoy_monito" and "vr-mapa-dos" in r["clase"]
    assert r["hash"] == "#monito/holanda" and r["evita"] == [True, True] and r["rol"] == "link"   # el toque no pasa a la liga de la tarjeta
    assert r["coach"] == r["grupo"] == r["sin_zona"] == "sitio.viaje.hoy_mapa"   # sin Mi monito en el coach, en los grupos ni sin zona
