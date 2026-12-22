"""Tu viaje, the fixed photo of a route: which places carry a name and which drawings go small so that nothing piles up."""
import json
import subprocess
from types import SimpleNamespace

import pytest
from test_sitio_arte import DOM, SITE, con_node

import viaje
from dashboard import viaje as v
from web import viaje as web_viaje


def _ruta(pais, rid):
    p = viaje.cargar(pais)
    return p, next(r for r in p["rutas"] + p["grupo"] if r["id"] == rid)


def _nombres(pais, rid, km, sentido="ida"):
    p, r = _ruta(pais, rid)
    return [([p["inicio"]["nombre"]] + [q["nombre"] for q in r["paradas"]])[i] for i in v.nombres_visibles(r, km, sentido)]


def test_nombres_sin_ruta_en_curso_son_inicio_y_destino():
    assert _nombres("camino_primitivo", "fisterra", 0) == ["Oviedo", "Fisterra"]
    assert _nombres("camino_primitivo", "fisterra", 400) == ["Oviedo", "Fisterra"]


def test_nombres_en_camino_suman_ultimo_pasado_y_siguiente():
    assert _nombres("camino_primitivo", "fisterra", 100) == ["Oviedo", "Pola de Allande", "Grandas de Salime", "Fisterra"]
    assert _nombres("camino_primitivo", "fisterra", 94) == ["Oviedo", "Pola de Allande", "Grandas de Salime", "Fisterra"]
    assert _nombres("camino_primitivo", "fisterra", 10) == ["Oviedo", "Grado", "Fisterra"]   # aún no pasa ninguno: el pasado es el inicio


def test_nombres_en_el_regreso_se_cuentan_desde_el_destino_pero_indexan_la_ida():
    p, r = _ruta("camino_primitivo", "lugo")
    # en el regreso a 20 km de Lugo: sale de Lugo (212) y viene Cádavo (182): los índices son los del trazo de ida
    nombres = _nombres("camino_primitivo", "lugo", 20, "regreso")
    assert nombres == ["Oviedo", "O Cádavo", "Lugo"]
    assert v.nombres_visibles(r, 0, "regreso") == [0, len(r["paradas"])]


def test_nombres_de_ruta_corta_y_de_grupo():
    assert len(v.nombres_visibles(_ruta("holanda", "keukenhof")[1], 10)) == 3
    r = _ruta("camino_primitivo", "santiago")[1]
    assert v.nombres_visibles(r, 100) == [0, 4, 5, 12]


def test_a_roomy_route_keeps_every_drawing_and_a_crowded_one_shrinks_some():
    p, r = _ruta("holanda", "keukenhof")
    assert v.dibujos_foto(p["inicio"], r, [0, 2]) == {"chicos": [], "sin_dibujo": []}
    p, r = _ruta("camino_primitivo", "fisterra")
    crowded = v.dibujos_foto(p["inicio"], r, [0, 4, 5, 16])
    assert crowded["chicos"] and not set(crowded["chicos"]) & set(crowded["sin_dibujo"])
    goal = len(r["paradas"])
    assert goal not in crowded["chicos"] + crowded["sin_dibujo"]   # the goal never gives way


def test_the_view_brings_names_and_small_drawings():
    req = SimpleNamespace(state=SimpleNamespace(idioma="es"))
    vista = web_viaje._en_mapa(req, *_ruta("camino_primitivo", "fisterra"), {"km": 100.0}, "ida")
    assert vista["nombres"] == [0, 4, 5, 16] and vista["chicos"] and "cerca" not in vista
    short = web_viaje._en_mapa(req, *_ruta("holanda", "keukenhof"), {"km": 0.0}, "ida")
    assert short["chicos"] == [] and short["sin_dibujo"] == [] and short["nombres"] == [0, 2]


def _photos(country):
    """Every route of the country, both ways and at several points of the way, as the site gets it."""
    data = viaje.cargar(country)
    req = SimpleNamespace(state=SimpleNamespace(idioma="es"))
    routes = {r["id"]: r for r in data["rutas"] + data["grupo"]}
    for route in routes.values():
        round_trip = route["paradas"][-1]["id"] == data["inicio"]["id"]
        for direction in ("ida",) if round_trip else ("ida", "regreso"):
            for km in sorted({0.0, route["km"], *(route["km"] * f for f in (0.2, 0.45, 0.7, 0.95))}):
                view = web_viaje._en_mapa(req, data, route, {"km": round(km, 1)}, direction)
                yield {"id": f"{route['id']} {direction} {round(km, 1)}", "reg": direction == "regreso", "km": view["km"],
                       "ruta": web_viaje._ruta(route), "view": {k: view[k] for k in ("nombres", "chicos", "sin_dibujo")}}


@con_node
@pytest.mark.parametrize("country", viaje.PAISES)
def test_no_drawings_overlap_in_the_photo_and_every_name_is_inside(country):
    mapa = web_viaje._mapa(viaje.cargar(country))
    source = "".join((SITE / f).read_text(encoding="utf-8") for f in ("viaje_dibujos.js", "mapa_camara.js", "viaje_mapa.js"))
    cases = list(_photos(country))
    js = DOM + source + f"""
T = (key) => key;
const mapa = {json.dumps(mapa)};
console.log(JSON.stringify({json.dumps(cases)}.map((c) => {{
  const route = c.reg ? VIAJE_MAPA.rutaAlReves(c.ruta, mapa.inicio) : c.ruta;
  const geo = {{ reg: c.reg, nombres: c.view.nombres, chicos: c.view.chicos, sinDibujo: c.view.sin_dibujo }};
  const svg = VIAJE_MAPA.mapaSVG({{ d: {{ mapa }}, ruta: c.ruta, km: c.km, alt: "", geo }});
  const boxes = (attribute) => [...svg.matchAll(new RegExp(attribute + '="([^"]+)"', "g"))].map((m) => m[1].split(" ").map(Number));
  const drawings = [...svg.matchAll(/class="v-dibujo" data-ocupa="([^"]+)"/g)].map((m) => m[1].split(" ").map(Number));
  const overlaps = drawings.filter((a, i) => drawings.slice(i + 1).some((b) => a[0] < b[2] && a[2] > b[0] && a[1] < b[3] && a[3] > b[1]));
  const outside = boxes("data-caja").filter(([x0, y0, x1, y1]) => x0 < 0 || y0 < 0 || x1 > 400 || y1 > 390);
  return {{ id: c.id, overlaps: overlaps.length, outside: outside.length, drawings: drawings.length, names: boxes("data-caja").length }};
}})));
"""
    result = subprocess.run(["node", "-"], input=js, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr[-1500:]
    out = json.loads(result.stdout)
    assert len(out) == len(cases) and all(o["drawings"] and o["names"] for o in out)
    assert [o for o in out if o["overlaps"] or o["outside"]] == []
