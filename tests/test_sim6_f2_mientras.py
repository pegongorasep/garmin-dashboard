"""Sim6 F2 item 1: «Mientras no estabas»: what was earned after the previous visit and is older than the festejo window (`ui.mientras`)."""
from datetime import date, datetime, timedelta, timezone

from ayudas import listo
from web.modelos import Premio, Sello, UsoDiario

HOY = date(2026, 11, 25)   # the local day of `ayudas.HOY`


def dia(n: int) -> date:
    return HOY - timedelta(days=n)


def visita(ctx, uid: int, d: date) -> None:
    with ctx.sesiones() as db:
        db.add(UsoDiario(usuario_id=uid, dia=d, evento="abrir", veces=1))
        db.commit()


def sello(ctx, uid: int, d: date, ruta="progreso", clave="p", **extra) -> None:
    with ctx.sesiones() as db:
        db.add(Sello(usuario_id=uid, pais="yucatan", ruta=ruta, clave=clave, fecha=d, ultima=d, idas=1, **extra))
        db.commit()


def premio(ctx, uid: int, d: date, clave="oro", zona="yucatan") -> None:
    with ctx.sesiones() as db:
        db.add(Premio(usuario_id=uid, zona=zona, clave=clave, fecha=d))
        db.commit()


def datos(cl) -> dict:
    return cl.get("/data.json").json()


def test_no_previous_visit_means_no_card(web_ctx):
    uid, cl = listo(web_ctx)
    sello(web_ctx, uid, dia(5))
    assert "mientras" not in datos(cl)["ui"]


def test_arrival_after_the_last_visit_and_older_than_the_window_is_listed(web_ctx):
    uid, cl = listo(web_ctx)
    visita(web_ctx, uid, dia(8))
    sello(web_ctx, uid, dia(5))
    m = datos(cl)["ui"]["mientras"]
    assert m["titulo"] == "Mientras no estabas"
    assert len(m["filas"]) == 1 and m["filas"][0].startswith("Llegaste a Progreso · ") and m["mas"] is None
    assert m["href"] == "#viaje/mio/pasaporte"
    assert datos(cl)["ui"]["avisos"]["mientras"]   # the fingerprint that «Ocultar» stores


def test_what_still_animates_or_was_already_seen_is_not_listed(web_ctx):
    uid, cl = listo(web_ctx)
    visita(web_ctx, uid, dia(6))
    sello(web_ctx, uid, dia(1), "izamal")   # yesterday: the festejo plays by itself
    sello(web_ctx, uid, dia(7), "chichen")   # before the last visit: it was seen
    assert "mientras" not in datos(cl)["ui"]


def test_prize_row_and_newest_first_with_a_cap_of_five(web_ctx):
    uid, cl = listo(web_ctx)
    visita(web_ctx, uid, dia(30))
    premio(web_ctx, uid, dia(4))
    for n, ruta in enumerate(("progreso", "izamal", "chichen", "campeche", "cancun", "bacalar", "vuelta"), start=3):
        sello(web_ctx, uid, dia(n + 2), ruta)
    m = datos(cl)["ui"]["mientras"]
    assert len(m["filas"]) == 5 and m["filas"][0].startswith("Ganaste: ") and m["mas"] == "y 3 más"
    assert "¡" not in m["filas"][0] and "Ganaste: Ganaste" not in " ".join(m["filas"])   # plain rows, never the word twice


def test_it_goes_away_on_the_next_days_visit(web_ctx):
    uid, cl = listo(web_ctx)
    visita(web_ctx, uid, dia(8))
    sello(web_ctx, uid, dia(5))
    assert "mientras" in datos(cl)["ui"]
    visita(web_ctx, uid, HOY)   # today's open is recorded: the same day it still shows
    assert "mientras" in datos(cl)["ui"]
    web_ctx.app.state.reloj = lambda: datetime(2026, 11, 26, 18, 0, tzinfo=timezone.utc)   # tomorrow: today's visit is the previous one
    assert "mientras" not in datos(cl)["ui"]


def test_a_group_arrival_names_the_group(web_ctx):
    uid, cl = listo(web_ctx)
    visita(web_ctx, uid, dia(8))
    with web_ctx.sesiones() as db:
        db.add(Sello(usuario_id=uid, pais="yucatan", ruta="progreso", clave="g99", grupo_nombre="Los Pech", fecha=dia(4), ultima=dia(4), idas=1))
        db.commit()
    fila = datos(cl)["ui"]["mientras"]["filas"][0]
    assert fila.startswith("Los Pech llegó a Progreso · ")
