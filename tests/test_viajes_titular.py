"""P5 (docs/PLAN_PULIDO.md): the headline of each trip on Viajes (`viajes_orden.titular`) and the options of «+ Nuevo viaje» (`ui.sencillo.nuevo`).
Python builds every phrase (number, unit, city, singular or plural, es and en); the name of the person is added by the site, never here."""
import pytest

from dashboard import validar
from web import viajes_orden
from web.viajes_orden import titular

CAMINO = {"estado": "en_camino", "ruta": "Progreso", "sentido": "ida", "falta": {"lugar": "Dzibilchaltún", "km": 17.0}}
LLEGO = {"estado": "llego", "ruta": "Progreso"}


def test_on_the_way_says_the_distance_left_big_and_the_city():
    t = titular("en_camino", CAMINO)
    assert t == {"etiqueta": "Tu viaje a Progreso", "pre": "Te faltan", "pre_n": "te faltan", "cifra": "17", "unidad": "km",
                 "post": "para Dzibilchaltún"}


def test_singular_and_decimals():
    assert titular("en_camino", {**CAMINO, "falta": {"lugar": "X", "km": 1.0}})["pre"] == "Te falta"
    t = titular("en_camino", {**CAMINO, "falta": {"lugar": "X", "km": 0.54}})
    assert (t["pre"], t["cifra"]) == ("Te faltan", "0.5")
    assert titular("en_camino", {**CAMINO, "falta": {"lugar": "X", "km": 12.34}})["cifra"] == "12.3"


def test_miles_convert_the_number_and_the_unit():
    t = titular("en_camino", CAMINO, unidad="mi")
    assert (t["cifra"], t["unidad"]) == ("10.6", "mi")
    assert titular("en_camino", {**CAMINO, "falta": {"lugar": "X", "km": 1.609344}}, unidad="mi")["pre"] == "Te falta"


def test_english():
    t = titular("en_camino", CAMINO, "en")
    assert (t["etiqueta"], t["pre"], t["pre_n"], t["post"]) == ("Your trip to Progreso", "You're", "you're", "from Dzibilchaltún")
    assert titular("llego", LLEGO, "en")["pre"] == "You made it to Progreso!"
    assert titular("sin_ruta", None, "en")["pre"] == "Where to?"


def test_regreso_changes_only_the_label():
    t = titular("en_camino", {**CAMINO, "sentido": "regreso"})
    assert t["etiqueta"] == "Regreso a Progreso" and t["cifra"] == "17"


def test_walking_version_name_is_used():
    t = titular("en_camino", {**CAMINO, "version": "Progreso · versión caminata"})
    assert t["etiqueta"] == "Tu viaje a Progreso · caminata"


def test_arrived_keeps_the_brand_voice_as_the_label():
    t = titular("llego", LLEGO)
    assert t == {"etiqueta": "Ahí la llevas", "pre": "¡Llegaste a Progreso!", "pre_n": "¡llegaste a Progreso!"}


def test_no_route_invites_to_start():
    assert titular("sin_ruta", None) == {"etiqueta": "Tu viaje", "pre": "¿A dónde vamos?", "pre_n": "¿a dónde vamos?"}


def test_group_states():
    t = titular("en_camino", CAMINO, propio=False)
    assert (t["etiqueta"], t["pre"], t["pre_n"], t["cifra"]) == ("Viaje a Progreso", "Al grupo le faltan", "al grupo le faltan", "17")
    assert titular("llego", LLEGO, propio=False)["pre"] == "¡Tu grupo llegó a Progreso!"
    assert titular("sin_ruta", None, propio=False, admin=True) == {"etiqueta": "Viaje del grupo", "pre": "¿A dónde va el grupo?", "pre_n": "¿a dónde va el grupo?"}
    assert titular("sin_ruta", None, propio=False)["pre"] == "El grupo aún no tiene ruta"


def test_on_the_way_without_a_distance_falls_back_to_the_label():
    t = titular("en_camino", {"estado": "en_camino", "ruta": "Progreso"})
    assert t["pre"] == "Tu viaje a Progreso" and "cifra" not in t


@pytest.mark.parametrize("tarjeta, estado, propio", [(CAMINO, "en_camino", True), (LLEGO, "llego", True), (None, "sin_ruta", True),
                                                    (CAMINO, "en_camino", False), (None, "sin_ruta", False)])
def test_every_headline_passes_the_whitelist(tarjeta, estado, propio):
    for unidad in ("km", "mi"):
        item = {"tipo": "personal", "estado": estado, "titular": titular(estado, tarjeta, "es", unidad, propio)}
        assert validar._sencillo_vale({"viajes": [item], "puede_empezar": True, "nuevo": ["crear", "unirme"]})


def test_the_whitelist_refuses_a_stray_key_in_the_headline():
    item = {"tipo": "personal", "estado": "sin_ruta", "titular": {**titular("sin_ruta", None), "nombre": "Ana"}}
    assert not validar._sencillo_vale({"viajes": [item], "puede_empezar": True})


def test_new_trip_options(web_ctx):
    from datetime import date
    from test_web_sencillo import mundo
    from web.modelos import Usuario
    m = mundo(web_ctx)
    with m.ctx.sesiones() as db:
        u = db.get(Usuario, m.ids["Ana"])
        sin_viaje = viajes_orden.armar(db, u, date(2026, 11, 24), None, [])
        en_camino = viajes_orden.armar(db, u, date(2026, 11, 24), {"estado": "en_camino", "ruta": "Progreso", "falta": {"lugar": "X", "km": 3}}, [])
    assert sin_viaje["nuevo"] == ["empezar", "crear", "unirme"] and sin_viaje["puede_empezar"] is True
    assert en_camino["nuevo"] == ["crear", "unirme"] and en_camino["puede_empezar"] is False
    assert [x["titular"]["pre"] for x in en_camino["viajes"] if x["tipo"] == "personal"] == ["Te faltan"]


def test_headline_names_a_stop_that_is_the_place_just_reached_as_passing_again():
    """Simulation 2: right after arriving at Chichén Itzá the card said «te faltan 15.6 km para Chichén Itzá»."""
    t = titular("en_camino", {"ruta": "Valladolid", "falta": {"lugar": "Chichén Itzá", "km": 15.6, "repite": True}})
    assert t["post"] == "para la siguiente parada: Chichén Itzá"
    t = titular("en_camino", {"ruta": "Valladolid", "falta": {"lugar": "Chichén Itzá", "km": 15.6}})
    assert t["post"] == "para Chichén Itzá"
    assert validar._falta_vale({"lugar": "Chichén Itzá", "km": 15.6, "repite": True})


def test_small_label_says_the_walking_version_short():
    """The label above the headline is one line: «Viaje a Vuelta a la península · versión caminata» got cut with «…» on a phone."""
    larga = {**CAMINO, "ruta": "Vuelta a la península", "version": "Vuelta a la península · versión caminata"}
    assert titular("en_camino", larga, propio=False)["etiqueta"] == "Viaje a Vuelta a la península · caminata"
    assert titular("en_camino", larga, "en")["etiqueta"] == "Your trip to Vuelta a la península · walking"
