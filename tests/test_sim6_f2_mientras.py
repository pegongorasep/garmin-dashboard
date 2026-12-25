"""Sim6 F2 item 1: «Mientras no estabas»: what was earned after the previous visit and is older than the festejo window (`ui.mientras`)."""
from datetime import date, datetime, timedelta, timezone

from ayudas import listo
from web.modelos import DatoGarmin, Premio, Sello, UsoDiario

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


# --- the return line: no rows, but a group advanced while the person was away ---------------------------------------------------

def _mundo_con_viaje(web_ctx, visita_dia=20, hoy_dia=25):
    from test_web_viaje_grupo import Mundo
    m = Mundo(web_ctx)
    m.elegir("campeche")   # 3 people: 250 km, so nobody arrives
    visita(web_ctx, m.ids["Ana"], date(2026, 11, visita_dia))
    m.dia(hoy_dia)
    return m


def test_return_line_names_the_group_that_advanced_without_the_persons_own_km(web_ctx):
    m = _mundo_con_viaje(web_ctx)
    m.corre("Beto", 22, 20.0)
    m.corre("Carla", 23, 3.4)
    with m.ctx.sesiones() as db:   # her own km are not told to her (her data.json needs a full activity)
        db.add(DatoGarmin(usuario_id=m.ids["Ana"], tipo="actividad", clave="suya", contenido={
            "startTimeLocal": "2026-11-22T07:00:00", "activityType": {"typeKey": "running"}, "distance": 50000.0, "duration": 3000.0}))
        db.commit()
    m.corre("Beto", 19, 40.0)   # before the trip began: it does not count
    r = m.cl["Ana"].get("/data.json").json()["ui"]
    assert r["mientras"]["filas"] == ["Los Fieras avanzó 23 km"] and r["mientras"]["mas"] is None
    assert r["mientras"]["href"] == f"#juntos/{m.gid}/viaje" and r["mientras"]["enlace"] == "Ver el viaje"
    assert "huella" not in r["mientras"] and r["avisos"]["mientras"]


def test_return_line_needs_three_days_km_from_people_who_share_and_a_group(web_ctx):
    m = _mundo_con_viaje(web_ctx, visita_dia=23)   # only two days away
    m.corre("Beto", 24, 20.0)
    assert "mientras" not in m.cl["Ana"].get("/data.json").json()["ui"]
    m.post("Beto", f"/grupos/{m.gid}/pausar", pausado="1")   # a paused member's km are not shared
    m.post("Carla", f"/grupos/{m.gid}/salir")
    with m.ctx.sesiones() as db:
        db.add(UsoDiario(usuario_id=m.ids["Ana"], dia=date(2026, 11, 20), evento="abrir", veces=1))
        db.commit()
    assert "mientras" not in m.cl["Ana"].get("/data.json").json()["ui"]   # nobody left sharing with km: no card


def test_return_line_with_rows_keeps_the_rows_and_the_line_does_not_come_back_hidden(web_ctx):
    m = _mundo_con_viaje(web_ctx)
    m.corre("Beto", 22, 20.0)
    ui = m.cl["Ana"].get("/data.json").json()["ui"]
    huella = ui["avisos"]["mientras"]
    m.corre("Beto", 23, 5.0)   # more km later the same day of use: same fingerprint, a hidden card stays hidden
    assert m.cl["Ana"].get("/data.json").json()["ui"]["avisos"]["mientras"] == huella
    visita(web_ctx, m.ids["Ana"], date(2026, 11, 25))
    m.dia(26)   # the next day's visit moves the previous one forward: under three days, no card
    assert "mientras" not in m.cl["Ana"].get("/data.json").json()["ui"]


def test_return_line_in_miles(web_ctx):
    m = _mundo_con_viaje(web_ctx)
    m.corre("Beto", 22, 23.0)
    with m.ctx.sesiones() as db:
        from web.modelos import Usuario
        db.get(Usuario, m.ids["Ana"]).unidades = "mi"
        db.commit()
    assert m.cl["Ana"].get("/data.json").json()["ui"]["mientras"]["filas"] == ["Los Fieras avanzó 14.3 mi"]
