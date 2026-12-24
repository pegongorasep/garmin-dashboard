"""The day light decides today's session only with last night's sleep from the phone (engine and web)."""
from datetime import date, timedelta

from ayudas import AHORA, CONFIG_FIXTURE, ROOT, dar, fixture, listo
from dashboard import build
from dashboard.metricas import recuperacion
from web.modelos import DatoGarmin, Noche, RestingHeartRate

TODAY = AHORA.date()
NEUTRAL = {"color": "sin_datos", "fuera": 0, "repetir_semana": False}


def engine(data: dict) -> dict:
    return build.build(data, build.load(ROOT / "plan" / "plan.example.json"), CONFIG_FIXTURE, AHORA)["hoy"]


def bad_tube_data() -> dict:
    """Watch rows of the tube that would turn the light red on both of the last two days."""
    data = fixture()
    days = {TODAY.isoformat(), (TODAY - timedelta(days=1)).isoformat()}
    data["sleep"] = [{**r, "sleepTimeSeconds": 10000} if r["calendarDate"] in days else r for r in data["sleep"]]
    data["hrv"] = [{**r, "lastNightAvg": 20, "status": "LOW"} if r["calendarDate"] in days else r for r in data["hrv"]]
    return data


def phone_row(seconds: int) -> dict:
    return {"calendarDate": TODAY.isoformat(), "sleepTimeSeconds": seconds, "phone_stages": True}


def assert_silent(today: dict):
    card = today["tarjeta"]
    assert today["semaforo"] == NEUTRAL and today["señales"] == []
    assert card["motivo"] is None and card["repetir"] is False and card["aviso"] is None
    assert card["version"] in ("normal", None) and card["opciones"] == [] and card["recomendada"] is None


def test_tube_data_alone_proposes_nothing():
    assert_silent(engine(bad_tube_data()))


def test_no_phone_night_today_proposes_nothing_even_with_phone_resting_heart_rate():
    data = bad_tube_data()
    yesterday = (TODAY - timedelta(days=1)).isoformat()
    data["phone_sleep"] = [{"calendarDate": yesterday, "sleepTimeSeconds": 10000}]
    data["resting_phone"] = [{"calendarDate": TODAY.isoformat(), "heartRate": {"restingValue": 90}}]
    assert_silent(engine(data))


def test_a_bad_phone_night_makes_the_session_easy_and_says_why():
    data = {**fixture(), "phone_sleep": [phone_row(10000)]}
    today = engine(data)
    assert today["semaforo"]["color"] == "amarillo" and today["tarjeta"]["version"] == "suave"
    assert today["tarjeta"]["motivo"] == "Dormiste poco" and today["tarjeta"]["recomendada"] == "suave"


def test_the_phone_values_win_over_a_tube_row_of_the_same_date():
    data = fixture()   # the tube rows of today are good
    data["phone_sleep"] = [phone_row(10000)]
    data["phone_hrv"] = [{"calendarDate": TODAY.isoformat(), "lastNightAvg": 20, "phone_kind": "sdnn",
                          "baseline": {"lowUpper": 30, "balancedLow": 40, "balancedUpper": 60}}]
    today = engine(data)
    assert today["semaforo"]["color"] == "rojo" and today["tarjeta"]["version"] == "descanso"
    assert [s["valor"] for s in today["señales"]] == [20, None, 2.78]


def test_tube_values_of_last_night_do_not_count_next_to_a_good_phone_night():
    today = engine({**bad_tube_data(), "phone_sleep": [phone_row(28000)]})
    assert today["semaforo"]["color"] == "verde" and [s["estado"] for s in today["señales"]] == ["sin_dato", "sin_dato", "ok"]


def test_phone_resting_heart_rate_is_compared_with_the_history_of_any_source():
    data = {**fixture(), "phone_sleep": [phone_row(28000)],
            "resting_phone": [{"calendarDate": TODAY.isoformat(), "heartRate": {"restingValue": 70}}]}
    signal = recuperacion.light_signals(TODAY, data, CONFIG_FIXTURE)["rhr"]
    assert (signal["estado"], signal["valor"], signal["referencia"]) == ("fuera", 70, 60)


def rows_for(uid: int, today: date, seconds: int) -> list:
    return [Noche(usuario_id=uid, fecha=today, fuente="apple", dormido_s=seconds),
            RestingHeartRate(usuario_id=uid, fecha=today, bpm=80, fuente="apple")]


def test_data_json_and_the_coach_view(web_ctx):
    uid, athlete = listo(web_ctx, "athlete@x.com")
    _, coach = listo(web_ctx, "coach@x.com", con_plan=False)
    assert dar(athlete, "coach@x.com").status_code == 303
    today = date.fromisoformat(athlete.get("/data.json").json()["generado"][:10])

    def add(*rows):
        with web_ctx.sesiones() as db:
            db.add_all(rows)
            db.commit()
    # a short night from the tube only: silence
    add(DatoGarmin(usuario_id=uid, tipo="sueno", clave=today.isoformat(),
                   contenido={"calendarDate": today.isoformat(), "sleepTimeSeconds": 30000}))
    assert athlete.get("/data.json").json()["hoy"]["semaforo"] == NEUTRAL
    # the phone night of the same date is used, not hidden behind the tube row
    add(*rows_for(uid, today, 10000))
    hoy = athlete.get("/data.json").json()["hoy"]
    assert hoy["semaforo"]["color"] != "sin_datos" and {s["id"]: s["estado"] for s in hoy["señales"]}["sueno"] == "fuera"
    assert "Dormiste poco" in hoy["tarjeta"]["motivo"]
    seen = coach.get(f"/a/{uid}/data.json").json()
    assert seen["hoy"]["semaforo"] == NEUTRAL and seen["hoy"]["señales"] == []
    assert all(d["luz"] is None for week in seen["semanas_hoy"] for d in week["dias"])
    page = coach.get("/coach").text
    assert "Semana del plan" in page and "Semáforo" not in page and "amarillo" not in page and "rojo" not in page


def test_days_before_the_cut_off_keep_the_light_of_any_source(monkeypatch):
    """History does not change: a past day judged with tube data keeps that light; from the cut-off on, only the phone counts."""
    from datetime import date, timedelta

    from dashboard.metricas import recuperacion
    day = date(2026, 12, 20)
    monkeypatch.setattr(recuperacion, "PHONE_ONLY_SINCE", date(2026, 12, 24))
    seen = []
    monkeypatch.setattr(recuperacion, "signals", lambda d, data, config: seen.append(data) or {})
    data = {"sleep": [{"calendarDate": day.isoformat(), "sleepTimeSeconds": 3 * 3600}]}
    recuperacion.light_signals(day, data, {})
    recuperacion.light_signals(day + timedelta(days=10), data, {})
    assert seen == [data, {}]
