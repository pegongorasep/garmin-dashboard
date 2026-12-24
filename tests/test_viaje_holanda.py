"""Tu viaje V6: los yaml de los dos países, sus dibujos y la geografía (los lugares del lado correcto de la costa)."""
import re
from pathlib import Path

import pytest

import viaje

SITE = Path(__file__).resolve().parent.parent / "site"
# los dibujos de los lugares (DIB) y los adornos del mapa (DECO)
JS = (SITE / "viaje_dibujos.js").read_text(encoding="utf-8") + "".join((SITE / n).read_text(encoding="utf-8") for n in ("viaje_mapa.js", "viaje_pasaporte.js", "viaje.js"))


def _llaves(nombre: str) -> set:
    """Las claves del objeto `const <nombre> = { ... };` de viaje_dibujos.js o viaje.js (cada una a 4 espacios, `clave:`)."""
    cuerpo = JS.split(f"const {nombre} = {{", 1)[1].split("\n  };", 1)[0]
    return set(re.findall(r"^    (\w+): ", cuerpo, re.M))


def _dentro(x, y, poligono) -> bool:
    z = False
    for i in range(len(poligono)):
        (a, b), (e, f) = poligono[i], poligono[i - 1]
        if (b > y) != (f > y) and x < (e - a) * (y - b) / (f - b) + a:
            z = not z
    return z


def _lugares(p):
    yield p["inicio"]["nombre"], p["inicio"]["lon"], p["inicio"]["lat"], p["inicio"]["dibujo"]
    for clave in ("rutas", "grupo"):
        for r in p[clave]:
            for q in r["paradas"]:
                yield q["nombre"], q["lon"], q["lat"], q["dibujo"]


def test_los_dos_paises_estan_en_la_lista_y_sus_ids_no_chocan():
    assert viaje.PAISES == ("yucatan", "holanda", "camino_primitivo")
    ids = [{r["id"] for r in viaje.cargar(p)["rutas"] + viaje.cargar(p)["grupo"]} for p in viaje.PAISES]
    assert not (ids[0] & ids[1] or ids[0] & ids[2] or ids[1] & ids[2])   # los tramos y los sellos se guardan por id de ruta, sin país
    h = viaje.cargar("holanda")
    assert [(r["id"], r["km"]) for r in h["rutas"]] == [("keukenhof", 30), ("kinderdijk", 40), ("amsterdam", 50), ("giethoorn", 60), ("maastricht", 80), ("groninga", 100),
                                                                       ("vuelta_holanda", 200)]
    assert [(r["id"], r["km"]) for r in h["grupo"]] == [("keukenhof", 30), ("kinderdijk", 40), ("amsterdam", 50), ("giethoorn", 60), ("maastricht", 80), ("groninga", 100),
                                                                       ("vuelta_holanda", 120)]
    assert h["inicio"]["nombre"] == "La Haya" and h["corto"] == "Holanda"


@pytest.mark.parametrize("pais", viaje.PAISES)
def test_km_crecientes_ultimo_km_es_el_de_la_ruta_y_dibujos_existen(pais):
    p = viaje.cargar(pais)
    dib, deco = _llaves("DIB"), _llaves("DECO")
    for clave in ("rutas", "grupo"):
        for r in p[clave]:
            kms = [q["km"] for q in r["paradas"]]
            assert kms == sorted(set(kms)) and kms[-1] == r["km"] and r["dato"], (pais, r["id"])
    for nombre, _, _, dibujo in _lugares(p):
        assert dibujo in dib, (pais, nombre, dibujo)
    assert set(p["deco"]) <= deco and set(p["mar"]) <= deco and len(p["deco"]) == 2 and len(p["mar"]) == 2


@pytest.mark.parametrize("pais", viaje.PAISES)
def test_cada_lugar_tiene_su_nombre_en_ingles_o_cae_al_espanol(pais):
    es, en = viaje.cargar(pais), viaje.cargar(pais, "en")
    assert es["nombre"] and en["nombre"] and es["rutas"][0]["km"] == en["rutas"][0]["km"]
    for clave in ("rutas", "grupo"):
        for a, b in zip(es[clave], en[clave]):
            assert a["id"] == b["id"] and b["nombre"] and b["dato"] and b["dato"] != a["dato"], (pais, a["id"])   # todas las rutas traen dato_en
            assert [q["km"] for q in a["paradas"]] == [q["km"] for q in b["paradas"]]
    assert viaje.cargar("holanda", "fr") is viaje.cargar("holanda")   # idioma sin traducción: el español
    base = {"pais": "x", "inicio": ["a", "A", 0, 0, "a"], "costa": [], "rutas": [], "grupo": []}
    ruta = {"id": "r", "nombre": "R", "km": 20, "paradas": [["p", "P", 0, 0, 10, "a"], ["q", "Q", 0, 0, 20, "a", "Que"]]}
    x = viaje.validar({**base, "rutas": [ruta], "grupo": [ruta]}, "x")
    assert x["rutas"][0]["paradas"][0]["nombre_en"] == "" and x["rutas"][0]["paradas"][1]["nombre_en"] == "Que"
    en_x = viaje._en_idioma(x, "en")
    assert en_x["rutas"][0]["nombre"] == "R" and en_x["rutas"][0]["paradas"][0]["nombre"] == "P" and en_x["rutas"][0]["paradas"][1]["nombre"] == "Que"


def test_holanda_cada_lugar_cae_en_tierra_dentro_del_pais():
    p = viaje.cargar("holanda")
    assert p["agua"] and p["isla"]
    for nombre, lon, lat, _ in _lugares(p):
        assert 3.3 < lon < 7.3 and 50.7 < lat < 53.6, nombre   # dentro de los Países Bajos
        assert _dentro(lon, lat, p["costa"]), f"{nombre} cae en el mar"
        assert not _dentro(lon, lat, p["agua"]), f"{nombre} cae en el IJsselmeer"
    mar = [(4.0, 52.3), (4.3, 53.3), (5.2, 53.2)]   # el mar del Norte y el Wadden: fuera de tierra
    assert not any(_dentro(x, y, p["costa"]) for x, y in mar)
    assert _dentro(5.3, 52.85, p["agua"]) and not _dentro(5.9, 52.7, p["agua"]) and not _dentro(4.9, 52.37, p["agua"])   # el lago está donde debe
    assert all(0 < r["km"] for r in p["rutas"])


def test_holanda_la_costa_va_del_lado_correcto():
    """Lo que está junto al mar tiene el mar al oeste (o al norte) y la tierra al este: así se reconoce el mapa."""
    p = viaje.cargar("holanda")
    for nombre, x, y in [("Haarlem", 4.646, 52.387), ("Alkmaar", 4.753, 52.632), ("La Haya", 4.30, 52.07), ("Leiden", 4.48, 52.16), ("Den Oever", 5.04, 52.93)]:
        assert _dentro(x, y, p["costa"]), nombre
    for nombre, x, y in [("mar frente a La Haya", 4.0, 52.1), ("mar frente a Alkmaar", 4.4, 52.63), ("Wadden frente a Leeuwarden", 5.8, 53.5),
                         ("Texel queda aparte", 4.81, 53.09)]:
        assert not _dentro(x, y, p["costa"]), nombre
    assert abs(p["isla"][0] - 4.81) < 0.1 and p["isla"][1] - p["isla"][3] > 52.97   # Texel, al norte de Den Helder
