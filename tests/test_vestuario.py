"""Vestuario V1: catálogo por zona, sus validaciones y las reglas de lo que el monito lleva puesto."""
import copy

import pytest
import yaml

import viaje
from pathlib import Path

from dashboard import vestuario as v
from viaje import PAISES, ViajeError, validar_vestuario

RAIZ = Path(__file__).resolve().parent.parent


def _lugares(zona):
    return list(viaje.vestuario(zona)["lugares"])


@pytest.mark.parametrize("zona", PAISES)
def test_catalogos_cargan_y_cubren_todo_lugar(zona):
    cat = viaje.vestuario(zona)
    pais = viaje.cargar(zona)
    todos = {p["id"] for r in pais["rutas"] + pais["grupo"] for p in r["paradas"]} - {pais["inicio"]["id"]}
    assert set(cat["lugares"]) == todos
    assert len(cat["cosas"]) == len(todos)


def _crudo(zona):
    return yaml.safe_load((viaje.CARPETA / "vestuario" / f"{zona}.yaml").read_text(encoding="utf-8"))


def _truena(zona, cambia, mensaje):
    crudo = copy.deepcopy(_crudo(zona))
    cambia(crudo)
    with pytest.raises(ViajeError, match=mensaje):
        validar_vestuario(crudo, zona, viaje.cargar(zona))


def test_lugar_inexistente():
    _truena("yucatan", lambda c: c.update(narnia={**c["tulum"], "cosa": "otra_cosa"}), "no existe")


def test_la_salida_no_da_cosa():
    _truena("yucatan", lambda c: c.update(merida={**c["tulum"], "cosa": "otra_cosa"}), "no existe")


def test_ranura_invalida():
    _truena("yucatan", lambda c: c["tulum"].update(ranura="ojos"), "ranura")


def test_ranura_y_sobre_a_la_vez_o_ninguna():
    _truena("yucatan", lambda c: c["tulum"].update(sobre="jade"), "una de las dos")
    _truena("yucatan", lambda c: c["tulum"].pop("ranura"), "una de las dos")


def test_sobre_a_cosa_de_otra_zona():
    def cambia(c):
        c["tulum"].pop("ranura")
        c["tulum"]["sobre"] = "baston"
    _truena("yucatan", cambia, "misma zona")


def test_mejora_cuya_base_no_siempre_va_antes():
    # tulum solo está en la vuelta, y ahí campeche va antes; pero cancún (en rutas sin tulum) no tiene a tulum antes
    def cambia(c):
        c["cancun"].pop("ranura")
        c["cancun"]["sobre"] = "sombrero_playa"
    _truena("yucatan", cambia, "no pasas antes")
    # en el Camino la base debe ir antes: Grado (base) sobre Salas (mejora) no vale al revés
    def al_reves(c):
        c["grado"].pop("ranura")
        c["grado"]["sobre"] = "cinta_roja"
    _truena("camino_primitivo", al_reves, "no pasas antes")


def test_cosa_repetida_en_la_zona_y_entre_zonas():
    _truena("yucatan", lambda c: c["tulum"].update(cosa="jade"), "repetida")
    todas = (*PAISES, "baja_california")   # the ordered trips are read after the zones
    crudo = {z: copy.deepcopy(_crudo(z)) for z in todas}
    crudo["holanda"]["leiden"]["cosa"] = "jade"
    for z in todas:
        viaje.cargar(z)   # con la caché tibia `cargar` no llama a yaml.safe_load en medio (si no, depende de qué corrió antes)
    viaje._VESTUARIO.clear()
    try:
        orig = yaml.safe_load
        pendiente = iter(crudo[z] for z in todas)
        yaml.safe_load = lambda *_a, **_k: next(pendiente)
        with pytest.raises(ViajeError, match="zonas"):
            viaje.vestuario("yucatan")
    finally:
        yaml.safe_load = orig
        viaje._VESTUARIO.clear()


def test_lugar_sin_cosa():
    _truena("yucatan", lambda c: c.pop("tulum"), "no dan ninguna cosa")


def test_frase_larga():
    _truena("holanda", lambda c: c["leiden"].update(dato="x" * 101), "máximo 100")
    _truena("holanda", lambda c: c["leiden"].update(dato_en="x" * 101), "máximo 100")


def test_frase_faltante_e_id_de_cosa_raro():
    _truena("holanda", lambda c: c["leiden"].pop("dato_en"), "falta dato_en")
    _truena("holanda", lambda c: c["leiden"].update(cosa="Con Mayúscula"), "id de cosa")


@pytest.mark.parametrize("zona", PAISES)
def test_frases_cortas_en_los_dos_idiomas(zona):
    for x in viaje.vestuario(zona)["lugares"].values():
        assert len(x["dato"]) <= 100 and len(x["dato_en"]) <= 100


def test_i18n_de_cada_cosa():
    es, en = (yaml.safe_load((RAIZ / "i18n" / f"{l}.yaml").read_text(encoding="utf-8")) for l in ("es", "en"))
    for z in PAISES:
        for cosa in viaje.vestuario(z)["cosas"]:
            assert es.get(f"viaje.cosa.{cosa}"), cosa
            assert en.get(f"viaje.cosa.{cosa}"), cosa


# ---- reglas de la colección y de lo puesto ----
def el(c, **por_ranura):
    """Elecciones como las guarda la web: cada una con la cosa más nueva de su ranura al elegir."""
    return {r: {"cosa": cosa, "ultima": v.ultima_de(c).get(r)} for r, cosa in por_ranura.items()}



def test_coleccion_en_orden_de_ganar_y_sin_repetir():
    c = v.coleccion("camino_primitivo", ["oviedo", "grado", "salas", "grado", "narnia"])
    assert [x["cosa"] for x in c] == ["baston", "cinta_roja"]
    c = v.coleccion("yucatan", [("tulum", 5), ("jade_no", 1), ("dzibilchaltun", 9), ("izamal", 2)])
    assert [x["cosa"] for x in c] == ["playera_amarilla", "sombrero_playa", "jade"]


def test_una_cosa_por_ranura_la_mas_nueva():
    c = v.coleccion("yucatan", ["hopelchen", "tulum"])    # las dos son de cabeza
    assert v.puesto(c) == ["sombrero_playa"]
    assert v.puesto(c, el(c, cabeza="jipi")) == ["jipi"]    # elegir la anterior
    assert v.puesto(c, el(c, cabeza=None)) == []            # quitar
    assert v.puesto(c, el(c, cabeza="jade", ojos="x")) == ["sombrero_playa"]   # lo raro se ignora


def test_orden_de_pintado_por_ranura():
    c = v.coleccion("yucatan", ["hoctun", "tulum", "izamal", "dzibilchaltun"])
    assert v.puesto(c) == ["sombrero_playa", "jade", "playera_amarilla", "huaraches"]


def test_mejoras_van_con_su_base():
    ids = ["grado", "salas", "tineo", "grandas", "fonsagrada", "cadavo", "lugo"]
    c = v.coleccion("camino_primitivo", ids)
    p = v.puesto(c)
    assert set(p) == {x["cosa"] for x in c}
    assert p.index("cinta_roja") == p.index("baston") + 1 and p.index("calabaza") > p.index("cinta_roja")
    # sin la base puesta (quitaron el bastón), sus mejoras tampoco
    assert not {"baston", "cinta_roja", "calabaza"} & set(v.puesto(c, el(c, mano=None)))
    # las de la mochila siguen con la mochila
    assert "torrecita" in p and "torrecita" not in v.puesto(c, el(c, espalda=None))


def test_mejora_en_cadena_y_nada_sin_base():
    todo = [x["lugar"] for x in v.coleccion("camino_primitivo", _lugares("camino_primitivo"))]
    c = v.coleccion("camino_primitivo", todo)
    p = v.puesto(c)
    assert len(p) == 16 and len(set(p)) == 16
    assert p.index("concha_oro") == p.index("concha") + 1
    assert "concha_oro" not in v.puesto(c, el(c, espalda=None))
    assert v.puesto([]) == []
    # una mejora suelta (aún sin su base) no se pone
    solo = [x for x in c if x["cosa"] == "concha_oro"]
    assert v.puesto(solo) == []


def test_elegir_cosa_no_ganada_o_de_otra_ranura_se_ignora():
    c = v.coleccion("yucatan", ["tulum", "jade_no", "dzibilchaltun"])
    assert v.puesto(c, el(c, cabeza="jipi")) == ["sombrero_playa", "jade"]
    assert v.puesto(c, el(c, cuello="sombrero_playa")) == ["sombrero_playa", "jade"]


def test_eleccion_vencida_por_una_cosa_mas_nueva_y_cambiar_base_suelta_mejoras():
    viejo = v.coleccion("yucatan", ["hopelchen", "tulum"])
    assert v.puesto(viejo, {"cabeza": {"cosa": "jipi"}}) == ["sombrero_playa"]   # sin `ultima` no vale
    assert v.puesto(viejo, {"cabeza": "jipi"}) == ["sombrero_playa"]             # formato viejo, tampoco
    una = v.coleccion("yucatan", ["dzibilchaltun"])                               # solo el jade en el cuello
    e = el(una, cuello=None)
    assert v.puesto(una, e) == []
    dos = v.coleccion("yucatan", ["dzibilchaltun", "campeche"])                   # llega el paliacate: lo nuevo se pone solo
    assert v.puesto(dos, e) == ["paliacate"]
    c = v.coleccion("camino_primitivo", ["grado", "salas", "tineo", "grandas"])
    assert "cinta_roja" in v.puesto(c)
    assert "cinta_roja" not in v.puesto(c, el(c, mano=None))                    # quitar la base quita sus mejoras
    assert "cinta_roja" not in v.puesto(c, el(c, espalda=None, mano=None))
