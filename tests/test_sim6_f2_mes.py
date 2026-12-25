"""Sim6 F2 item 2: «Tu febrero», the recap of the month that just ended (`hoy.tu_mes`, first 7 days of a month; web adds `llegadas`)."""
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from ayudas import CONFIG_FIXTURE, fixture, listo
from dashboard import build
from test_build import _act, revisar_privacidad
from web.modelos import Sello

ROOT = Path(__file__).parent.parent


def correr(dia: str, km: float, i: int, tipo="running", minutos=30):
    return _act(i, dia, tipo, minutos=minutos, distance=km * 1000.0)


def mes(dia_hoy: str, actividades: list, config=CONFIG_FIXTURE):
    data = {**fixture(), "activities": actividades}
    hoy = date.fromisoformat(dia_hoy)
    out = build.build(data, build.load(ROOT / "plan" / "plan.example.json"), config, datetime(hoy.year, hoy.month, hoy.day, 12, 0, tzinfo=ZoneInfo("America/Merida")))
    return out["hoy"].get("tu_mes"), out


def test_only_in_the_first_seven_days_with_the_month_that_ended():
    acts = [correr("2026-11-03", 5, 1), correr("2026-11-10", 8.2, 2), correr("2026-11-20", 6, 3, minutos=40), correr("2026-11-21", 2, 4, "walking", 40)]
    m, out = mes("2026-12-03", acts)
    assert m["titulo"] == "Tu noviembre"
    assert (m["corridas"], m["caminatas"], m["dias_activos"]) == (3, 1, 4)
    assert m["km"] == 21.2 and m["minutos"] == 140
    assert m["larga"] == {"tipo": "corrida", "km": 8.2}
    assert m["cuenta"] == "3 corridas y 1 caminata"
    assert mes("2026-12-08", acts)[0] is None and mes("2026-11-30", acts)[0] is None
    revisar_privacidad(out)


def test_comparison_only_when_more_than_the_month_before():
    antes = [correr("2026-10-05", 5, 10), correr("2026-10-12", 4, 11)]
    nov = [correr("2026-11-03", 8, 1), correr("2026-11-10", 8, 2)]
    m, _ = mes("2026-12-02", [*antes, *nov])
    assert m["vs"] == {"mes": "octubre", "km": 7.0}
    menos, _ = mes("2026-12-02", [*antes, correr("2026-11-03", 3, 1)])
    assert "vs" not in menos
    sin_anterior, _ = mes("2026-12-02", nov)
    assert "vs" not in sin_anterior


def test_a_month_without_activity_has_no_card():
    assert mes("2026-12-02", [correr("2026-10-05", 5, 10)])[0] is None


def test_walks_only_month_is_the_longest_walk():
    m, _ = mes("2026-12-02", [correr("2026-11-03", 3, 1, "walking"), correr("2026-11-09", 4.5, 2, "walking")])
    assert m["larga"] == {"tipo": "caminata", "km": 4.5}


def test_english_names():
    m, _ = mes("2026-12-02", [correr("2026-11-03", 3, 1)], {**CONFIG_FIXTURE, "idioma": "en"})
    assert m["titulo"] == "Your November"


def test_web_adds_the_arrivals_of_the_month_and_the_ocultar_fingerprint(web_ctx):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        db.add(Sello(usuario_id=uid, pais="yucatan", ruta="progreso", clave="p", fecha=date(2026, 10, 20), ultima=date(2026, 10, 20), idas=1))
        db.add(Sello(usuario_id=uid, pais="yucatan", ruta="izamal", clave="p", fecha=date(2026, 9, 2), ultima=date(2026, 9, 2), idas=1))
        db.commit()
    from datetime import timezone
    from web.modelos import DatoGarmin
    with web_ctx.sesiones() as db:
        db.add(DatoGarmin(usuario_id=uid, tipo="actividad", clave="o1", contenido={"id": "o1", "startTimeLocal": "2026-10-20T07:00:00",
                          "activityType": {"typeKey": "running"}, "distance": 5000, "duration": 1800}))
        db.commit()
    web_ctx.app.state.reloj = lambda: datetime(2026, 11, 3, 18, 0, tzinfo=timezone.utc)
    d = cl.get("/data.json").json()
    assert d["hoy"]["tu_mes"]["titulo"] == "Tu octubre" and d["hoy"]["tu_mes"]["llegadas"] == 1
    assert d["ui"]["avisos"]["mes"]
