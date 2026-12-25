"""Sim baja3: fixes found by looking at Baja California on the simulated phone."""
import re
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"


def test_pet_chooser_loop_survives_drawing_the_figure():
    """`figura()` runs right after the chooser is built; if it cancelled `eligeLoop` the two pets stayed unposed for ever
    (found on the phone: head on the ground, body floating above it). Only a full `detener()` may cancel the chooser."""
    code = (SITE / "vista_monito.js").read_text()
    assert re.search(r"function detener\(conservaElige\)", code)
    assert "if (!conservaElige) cancelAnimationFrame(eligeLoop);" in code
    for name in ("figura(entra)", "baila()", "bailar(nivel)"):
        body = code.split(f"function {name}", 1)[1].split("detener(", 1)[1]
        assert body.startswith("true)"), f"{name} must call detener(true)"


def test_the_arrival_at_the_last_goal_of_the_trip_says_so(web_ctx):
    """Baja, phone: after Los Cabos Hoy still said «seguir a la siguiente meta», but there is none: the trip is over."""
    from test_viaje_etapas import ORDEN, correr, empezar, persona
    uid, cl = persona(web_ctx, "bj3fin@x.com")
    empezar(web_ctx, uid)
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-25", 170)   # up to the first goal (Cataviña)
    ll = cl.get("/data.json").json()["ui"]["viaje"]["llegada"]
    assert ll["ruta_id"] == ORDEN[2] and ll["meta"] is True and "fin" not in ll
    with web_ctx.sesiones() as db:
        correr(db, uid, "2026-11-26", 400)   # the rest of the 546 km
    ll = cl.get("/data.json").json()["ui"]["viaje"]["llegada"]
    assert ll["ruta_id"] == ORDEN[-1] and ll["meta"] is True and ll["fin"] is True


def test_celebra_hoy_last_goal_line_node():
    """The Hoy festejo of the last goal uses `fin_linea` (another trip or another lap), the others `meta_linea`."""
    import json
    import shutil
    import subprocess
    if shutil.which("node") is None:
        return
    from test_sitio_celebra_hoy import _node
    r = _node("""
const ll = (extra) => ({ llegada: { id: "p-bc_catavina-ida-1", ruta: "Cataviña", ruta_id: "bc_catavina", sentido: "ida", veces: 1, sello: {}, premios: [], ...extra }, fuente: {} });
const c = (x) => CELEBRA_HOY.contenidoViajes([], {}, [x]).lineas;
console.log(JSON.stringify([c(ll({ meta: true, href_viaje: "#viaje/mio" })), c(ll({ meta: true, fin: true, href_viaje: "#viaje/mio" }))]));
""")
    assert r == [["meta_linea"], ["fin_linea"]]


def test_short_sticker_names_of_baja_are_distinct_and_say_something():
    """The album stickers of Baja: «Ciudad Insurgentes» and «Ciudad Constitución» both became «Ciudad»; «Santa Rosalía» became «Santa»."""
    from web.viaje import _corto
    names = ["Ciudad Insurgentes", "Ciudad Constitución", "Santa Rosalía", "Punta Prieta", "Guerrero Negro", "San Quintín", "Todos Santos"]
    cortos = [_corto(n) for n in names]
    assert cortos == ["Insurgentes", "Constitución", "Rosalía", "Prieta", "Guerrero", "San Quintín", "Todos"]
    assert len(set(cortos)) == len(cortos)
    assert _corto("San Romao da Retorta") == "San Romao" and _corto("Grandas de Salime") == "Grandas"   # the Camino is unchanged
