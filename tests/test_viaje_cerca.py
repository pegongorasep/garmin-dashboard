"""Tu viaje, mapa con muchos pueblos (C4b): qué lugares llevan nombre a la vista y qué rutas abren el mapa acercado."""
from types import SimpleNamespace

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


def test_cerca_solo_en_rutas_largas_y_amontonadas():
    for rid in ("lugo", "santiago", "fisterra"):
        c = v.abre_cerca(*(lambda p, r: (p["inicio"], r))(*_ruta("camino_primitivo", rid)))
        assert c == {"ancho_km": 100, "eje": "x"}
    assert v.abre_cerca(*(lambda p, r: (p["inicio"], r))(*_ruta("camino_primitivo", "salas"))) is None
    for pais, rid in (("holanda", "keukenhof"), ("holanda", "amsterdam"), ("holanda", "giethoorn"), ("yucatan", "chichen"), ("yucatan", "vuelta")):
        p, r = _ruta(pais, rid)
        assert v.abre_cerca(p["inicio"], r) is None, (pais, rid)


def test_la_vista_trae_nombres_y_cerca():
    p, r = _ruta("camino_primitivo", "fisterra")
    req = SimpleNamespace(state=SimpleNamespace(idioma="es"))
    vista = web_viaje._en_mapa(req, p, r, {"km": 100.0}, "ida")
    assert vista["nombres"] == [0, 4, 5, 16] and vista["cerca"]["eje"] == "x"
    corta = web_viaje._en_mapa(req, *_ruta("holanda", "keukenhof"), {"km": 0.0}, "ida")
    assert corta["cerca"] is None and corta["nombres"] == [0, 2]
