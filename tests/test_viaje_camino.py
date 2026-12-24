"""Tu viaje: el país Camino Primitivo (`viaje/camino_primitivo.yaml`): carga, ids, km, geografía, búsqueda y escenas genéricas."""
import re
from pathlib import Path

import viaje
from test_viaje_holanda import _dentro, _lugares

SITE = Path(__file__).resolve().parent.parent / "site"
PLAN = {"salas": 47, "pola_allande": 94, "grandas": 131, "lugo": 212, "santiago": 313, "fisterra": 400}
LUGARES = {"oviedo", "grado", "salas", "tineo", "pola_allande", "grandas", "fonsagrada", "cadavo", "lugo", "san_romao", "melide", "arzua",
           "santiago", "negreira", "olveiroa", "cee", "fisterra"}


def test_carga_rutas_y_ids_de_lugar_del_plan():
    p = viaje.cargar("camino_primitivo")
    assert p["inicio"]["id"] == "oviedo" and p["corto"] == "Camino de Santiago" and p["variante"] == "Camino Primitivo" and p["isla"] and p["agua"] is None
    assert {r["id"]: r["km"] for r in p["rutas"]} == PLAN
    assert [(r["id"], r["km"]) for r in p["grupo"]] == [("santiago", 100)]   # per person: 100 km (25 walking), stops in proportion to the personal route
    ids = {p["inicio"]["id"]} | {q["id"] for r in p["rutas"] + p["grupo"] for q in r["paradas"]}
    assert ids == LUGARES
    en = viaje.cargar("camino_primitivo", "en")
    assert en["nombre"] == "Camino de Santiago" and en["corto"] == "Camino de Santiago" and en["variante"] == "Primitive Way"
    assert viaje.variante_de(p, "es") == "Camino Primitivo · desde Oviedo" and viaje.variante_de(en, "en") == "Primitive Way · from Oviedo"
    assert viaje.variante_de(viaje.cargar("yucatan"), "es") == ""


def test_ids_de_lugar_y_de_ruta_unicos_entre_paises():
    # un mismo id de lugar siempre es la misma ciudad (mismas coordenadas) y los ids de ruta no se repiten entre países
    visto = {}
    for pais in viaje.PAISES:
        d = viaje.cargar(pais)
        for r in d["rutas"] + d["grupo"]:
            for q in r["paradas"]:
                assert visto.setdefault(q["id"], (pais, q["lon"], q["lat"]))[0] == pais or q["id"] not in LUGARES, q["id"]
    cam = {r["id"] for r in viaje.cargar("camino_primitivo")["rutas"]}
    otros = {r["id"] for pa in ("yucatan", "holanda") for r in viaje.cargar(pa)["rutas"] + viaje.cargar(pa)["grupo"]}
    assert not cam & otros


def test_km_crecientes_y_misma_parada_con_mismo_km_en_todas_las_rutas():
    p = viaje.cargar("camino_primitivo")
    km = {}
    for r in p["rutas"] + p["grupo"]:
        kms = [q["km"] for q in r["paradas"]]
        assert kms == sorted(set(kms)) and kms[-1] == r["km"], r["id"]
        if r["km"] == 100:   # the group route: its stops are the personal ones scaled to 100 km (checked in test_rutas_reglas)
            continue
        for q in r["paradas"]:
            assert km.setdefault(q["id"], q["km"]) == q["km"], q["id"]   # un lugar está siempre al mismo km desde Oviedo
    assert km["grado"] == 25 and km["tineo"] == 66 and km["fonsagrada"] == 157 and km["melide"] == 260 and km["cee"] == 386


def test_buscar_ruta_encuentra_el_camino():
    assert viaje.buscar_ruta("fisterra")[0] == "camino_primitivo"
    pais, r = viaje.buscar_ruta("santiago", grupo=True)
    assert pais == "camino_primitivo" and r["km"] == 100
    assert viaje.ruta_de("camino_primitivo", "lugo", idioma="en")["dato_en"]


def test_cada_lugar_cae_en_tierra_y_el_mar_y_la_isla_quedan_fuera():
    p = viaje.cargar("camino_primitivo")
    for nombre, lon, lat, _ in _lugares(p):
        assert _dentro(lon, lat, p["costa"]), f"{nombre} cae en el mar"
    for nombre, x, y in [("mar frente a Gijón", -5.66, 43.8), ("mar frente a Fisterra", -9.6, 42.9), ("mar frente a A Coruña", -8.4, 43.6)]:
        assert not _dentro(x, y, p["costa"]), nombre
    assert not _dentro(p["isla"][0], p["isla"][1], p["costa"])   # Sálvora, aparte de la costa


def test_sus_ciudades_tienen_escena_propia():
    ciudades = {c["id"]: c for c in viaje.ciudades()}
    for lid in ("oviedo", "santiago", "salas", "lugo", "fisterra"):
        assert lid in ciudades and ciudades[lid]["dibujo"], lid
    propias = "".join((SITE / n).read_text(encoding="utf-8") for n in ("escenas_camino_primitivo.js",))
    for lid in ("oviedo", "santiago", "salas", "lugo", "grandas", "fisterra", "pola_allande"):
        assert re.search(rf'registrar\("salida-{lid}"', propias) and re.search(rf'registrar\("llegada-{lid}"', propias)
