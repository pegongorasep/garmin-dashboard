"""How long every route of the ladder takes, for groups of 1 to 6 with mixed paces (docs/PLAN_NIVELES_RUTAS.md, «Ritmos de referencia»).
Weekly km per person: running 6 / 10 / 20 (low, normal, high), walking 3 / 5 / 8. Nobody idle. Fixed numbers: the exact weeks from the km the
catalog gives, plus a seeded simulation with good and bad weeks (same method as the prototype that agreed these numbers)."""
import random
from itertools import combinations_with_replacement

import pytest

import viaje as datos_viaje
from web import viaje_grupo

CORRIENDO, CAMINANDO = (6, 10, 20), (3, 5, 8)
SEMANA_MES = 52 / 12   # weeks in a month
MAXIMO = 5 * SEMANA_MES            # every route at normal or high pace, and every route at low pace but the long personal one
MAXIMO_LARGA_PERSONAL_LENTO = 8 * SEMANA_MES
ESCALERA = [[r["id"], r["nivel"]] for r in datos_viaje.cargar("yucatan")["rutas"]]


def km_del_viaje(zona: str, ruta_id: str, personas: int) -> float:
    """A solo trip is the personal route; a group trip, km per person x people (the same function the start uses)."""
    if personas == 1:
        return datos_viaje.ruta_de(zona, ruta_id)["km"]
    return viaje_grupo.km_del_viaje(zona, ruta_id, personas)


def casos(modo: str):
    ritmos = CORRIENDO if modo == "correr" else CAMINANDO
    for personas in range(1, 7):
        for mezcla in combinations_with_replacement(ritmos, personas):
            yield personas, mezcla


@pytest.mark.parametrize("zona", ("yucatan", "holanda"))
@pytest.mark.parametrize("modo", ("correr", "caminar"))
def test_toda_la_escalera_llega_entre_una_semana_y_cinco_meses(zona, modo):
    sufijo = "__caminata" if modo == "caminar" else ""
    lento = (CORRIENDO if modo == "correr" else CAMINANDO)[0]
    for ruta_id, nivel in [[r["id"], r["nivel"]] for r in datos_viaje.cargar(zona)["rutas"]]:
        for personas, mezcla in casos(modo):
            semanas = km_del_viaje(zona, ruta_id + sufijo, personas) / sum(mezcla)
            larga_personal_lenta = nivel == 7 and personas == 1 and mezcla == (lento,)
            tope = MAXIMO_LARGA_PERSONAL_LENTO if larga_personal_lenta else MAXIMO
            assert 1 - 1e-9 <= semanas <= tope, (zona, ruta_id, modo, mezcla, round(semanas, 1))


def test_solo_la_larga_personal_a_ritmo_bajo_pasa_de_cinco_meses():
    pasan = []
    for modo, ritmos in (("correr", CORRIENDO), ("caminar", CAMINANDO)):
        sufijo = "__caminata" if modo == "caminar" else ""
        for ruta_id, nivel in ESCALERA:
            for personas, mezcla in casos(modo):
                if km_del_viaje("yucatan", ruta_id + sufijo, personas) / sum(mezcla) > MAXIMO:
                    pasan.append((ruta_id, modo, mezcla))
    assert pasan == [("vuelta", "correr", (6,))]   # 200 km at 6 km a week: 33 weeks, under the 8 months of the long one


def simular(total: float, ritmos: tuple, generador: random.Random) -> int:
    """Weeks to arrive when each week is between 40 % and 150 % of what each person usually does."""
    hecho, semanas = 0.0, 0
    while hecho < total and semanas < 400:
        semanas += 1
        hecho += sum(r * generador.uniform(0.4, 1.5) for r in ritmos)
    return semanas


@pytest.mark.parametrize("modo", ("correr", "caminar"))
def test_con_semanas_buenas_y_malas_la_mediana_sigue_dentro(modo):
    generador = random.Random(7)
    sufijo = "__caminata" if modo == "caminar" else ""
    lento = (CORRIENDO if modo == "correr" else CAMINANDO)[0]
    for ruta_id, nivel in ESCALERA:
        for personas, mezcla in casos(modo):
            total = km_del_viaje("yucatan", ruta_id + sufijo, personas)
            semanas = sorted(simular(total, mezcla, generador) for _ in range(15))
            mediana = semanas[len(semanas) // 2]
            larga_personal_lenta = nivel == 7 and personas == 1 and mezcla == (lento,)
            assert mediana >= 1, (ruta_id, mezcla)
            assert mediana <= (MAXIMO_LARGA_PERSONAL_LENTO if larga_personal_lenta else MAXIMO) + 2, (ruta_id, modo, mezcla, mediana)
