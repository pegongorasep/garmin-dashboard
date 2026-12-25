"""B4 (docs/PLAN_VIAJES_EN_ORDEN.md): what Baja California gives, by NUMBER of distinct stamps; off = nothing changes, what was won stays."""
from datetime import date, timedelta

import pytest
import sqlalchemy as sa

import viaje as datos_viaje
from dashboard import premios as motor
from dashboard import vestuario as motor_vestuario
from viaje import orden
from web import premios, vestuario, viajes_en_orden
from web.modelos import Premio, Sello, Usuario

ZONA = "baja_california"
ETAPAS = orden.stage_ids(ZONA)
HOY = date(2026, 12, 20)
POR_SELLOS = {"baile1": 1, "paliacate": 2, "baile2": 3, "botas": 4, "baile3": 5, "cinturon": 6, "mascota": 7, "chaleco": 8, "sombrero": 9}


def usuario(db, encendido=True):
    u = Usuario(correo="b4@x.com", nombre="Ana", apellido="P", viajes_en_orden=encendido)
    db.add(u)
    db.flush()
    return u.id


def sellos(db, uid, n, desde=0, sufijo="", clave="p", dia=HOY):
    """The stamps of stages `desde`..`desde + n - 1` (the ones already stored are skipped)."""
    ya = set(db.scalars(sa.select(Sello.ruta).where(Sello.usuario_id == uid, Sello.clave == clave)))
    for k, sid in enumerate(ETAPAS[desde:desde + n]):
        if sid + sufijo not in ya:
            db.add(Sello(usuario_id=uid, pais=ZONA, ruta=sid + sufijo, clave=clave, fecha=dia + timedelta(days=k), idas=1, ultima=dia + timedelta(days=k)))
    db.flush()


# ---- the rule (pure) ----
def test_thresholds_of_baja_are_data_by_number_of_stamps():
    assert motor.puntos_para(ZONA) == POR_SELLOS
    assert motor.POR_SELLOS[ZONA][0] == ("baile1", 1)   # one place, as data
    assert motor.debidos(ZONA, 0) == []
    assert motor.debidos(ZONA, 1) == ["baile1"]
    assert motor.debidos(ZONA, 4) == ["baile1", "paliacate", "baile2", "botas"]
    assert motor.debidos(ZONA, 9) == list(POR_SELLOS)


@pytest.mark.parametrize("zona", datos_viaje.PAISES)
def test_other_zones_keep_their_thresholds(zona):
    assert motor.puntos_para(zona) == {"baile1": 1, "baile2": 2, "baile3": 3, "mascota": 4}


def test_baja_pets_and_clothes_are_declared():
    assert motor.MASCOTAS[ZONA] == ("correcaminos", "zorrito")
    assert set(motor.COSA_DE_ROPA[ZONA]) == {c for c in POR_SELLOS if not c.startswith("baile") and c != "mascota"}
    cosas = set(motor.COSA_DE_ROPA[ZONA].values())
    assert cosas == set(datos_viaje.vestuario(ZONA)["cosas"])
    assert not cosas & {c for z in datos_viaje.PAISES for c in datos_viaje.vestuario(z)["cosas"]}   # unique across zones


# ---- stored prizes ----
def test_prizes_by_number_in_any_order_and_walking_counts_once(web_ctx):
    with web_ctx.sesiones() as db:
        uid = usuario(db)
        sellos(db, uid, 1, desde=6)   # the 7th stage first: any order
        sellos(db, uid, 1, desde=6, sufijo="__caminata")   # the same stage walked: one stamp more of it, not a new point
        premios.revisar(db, uid, HOY)
        db.commit()
        assert premios.puntos_de(db, uid, ZONA) == 1
        assert set(premios.ganados_de(db, uid, ZONA)) == {"baile1"}
        sellos(db, uid, 3, desde=0)
        premios.revisar(db, uid, HOY)
        db.commit()
        assert set(premios.ganados_de(db, uid, ZONA)) == {"baile1", "paliacate", "baile2", "botas"}
        sellos(db, uid, 6, desde=3)   # the stages 4..9 (the 7th was already there): 9 distinct in the end
        premios.revisar(db, uid, HOY)
        db.commit()
        ganados = set(premios.ganados_de(db, uid, ZONA))
        assert ganados == set(POR_SELLOS) | {"oro"}   # nine stamps: hat and the gold stamp together


def test_nothing_changes_for_the_other_zones(web_ctx):
    with web_ctx.sesiones() as db:
        uid = usuario(db)
        assert premios.calificados(db, uid)["yucatan"] == []
        assert premios.puntos_por_zona(db, uid)["yucatan"] == 0
        sellos(db, uid, 2)
        premios.revisar(db, uid, HOY)
        db.commit()
        assert {p.zona for p in premios.todos(db, uid)} == {"_", ZONA}


# ---- the switch: off hides, what was won stays ----
def test_switch_off_hides_but_keeps_the_prizes(web_ctx):
    with web_ctx.sesiones() as db:
        uid = usuario(db)
        premios.revisar(db, uid, HOY - timedelta(days=5))   # the silent first revision
        sellos(db, uid, 3)
        premios.revisar(db, uid, HOY)
        db.commit()
        assert premios.globito(db, uid, HOY, "es")["zona"] == ZONA
        viajes_en_orden.poner(db, "persona", uid, False)
        assert premios.globito(db, uid, HOY, "es") is None
        assert premios.recientes(db, uid, HOY, "es") == []
        assert set(premios.ganados_de(db, uid, ZONA)) == {"baile1", "paliacate", "baile2"}   # kept
        viajes_en_orden.poner(db, "persona", uid, True)
        assert {r["zona"] for r in premios.recientes(db, uid, HOY, "es", dias=30)} == {ZONA}


def test_texts_of_baja_prizes():
    assert premios.textos(ZONA, "baile2", False, "es")[0] == "¡Nuevo baile: Calabaceado 2!"
    assert premios.textos(ZONA, "paliacate", False, "es")[0] == "¡Nueva prenda: Paliacate vaquero!"
    assert premios.textos(ZONA, "sombrero", False, "es")[0] == "¡Nueva prenda: Sombrero vaquero!"
    assert premios.textos(ZONA, "mascota", False, "es")[0] == "¡Ganaste tu mascota de Baja California!"
    assert premios.textos(ZONA, "paliacate", False, "en")[0] == "New piece: Cowboy bandana!"


# ---- the wardrobe by number ----
def test_wardrobe_by_number_of_stamps(web_ctx):
    with web_ctx.sesiones() as db:
        uid = usuario(db)
        assert vestuario.de_persona(db, uid, ZONA) == []
        sellos(db, uid, 3)
        premios.revisar(db, uid, HOY)
        db.commit()
        assert vestuario.de_persona(db, uid, ZONA) == ["paliacate_baja"]
        sellos(db, uid, 6, desde=3)
        premios.revisar(db, uid, HOY)
        db.commit()
        puestas = vestuario.de_persona(db, uid, ZONA)
        assert sorted(puestas) == sorted(motor.COSA_DE_ROPA[ZONA].values())
        _, completas = vestuario.de_zonas_completo(db, uid, [ZONA])
        assert completas == {ZONA}


def test_wardrobe_collection_by_number_is_pure():
    ganadas = motor_vestuario.coleccion_por_numero(ZONA, [("paliacate", date(2026, 1, 2)), ("botas", date(2026, 1, 3))])
    assert [c["cosa"] for c in ganadas] == ["paliacate_baja", "botas_vaqueras"]
    assert [c["ranura"] for c in ganadas] == ["cuello", "pies"]
    assert motor_vestuario.puesto(ganadas) == ["botas_vaqueras", "paliacate_baja"] or sorted(motor_vestuario.puesto(ganadas)) == ["botas_vaqueras", "paliacate_baja"]


def test_baja_pieces_do_not_clash_by_slot():
    cat = datos_viaje.vestuario(ZONA)["cosas"]
    ranuras = [c["ranura"] for c in cat.values()]
    assert len(ranuras) == len(set(ranuras)) == 5   # one piece per slot, so none wears over another
