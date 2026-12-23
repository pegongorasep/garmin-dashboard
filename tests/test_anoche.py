"""The «last night» card: the builder (pure), the flag for a connection without nights and what the site paints."""
import shutil
from datetime import date, timedelta

import pytest

from dashboard.construir.anoche import last_night
from web.modelos import ConexionFuente, Noche

TODAY = date(2026, 12, 22)


def nights(count, field, value, **extra):
    """`count` rows of the nights right before today."""
    return [{"calendarDate": (TODAY - timedelta(days=i)).isoformat(), field: value, **extra} for i in range(1, count + 1)]


def today_row(field, value, **extra):
    return {"calendarDate": TODAY.isoformat(), field: value, **extra}


def sleep_of(seconds, previous=7):
    rows = nights(previous, "sleepTimeSeconds", 7 * 3600) + [today_row("sleepTimeSeconds", seconds)]
    return last_night({"sleep": rows}, TODAY)["sueno"]


@pytest.mark.parametrize("seconds,state", [(7 * 3600 - 46 * 60, "bajo"), (7 * 3600 - 45 * 60, "normal"),
                                           (7 * 3600 + 45 * 60, "normal"), (7 * 3600 + 46 * 60, "alto")])
def test_sleep_against_own_average(seconds, state):
    assert sleep_of(seconds)["estado"] == state


def test_sleep_texts_and_fewer_than_seven_nights():
    assert sleep_of(7 * 3600 + 20 * 60) == {"texto": "7 h 20 min", "promedio": "7 h 00 min", "estado": "normal"}
    assert sleep_of(7 * 3600, previous=6) == {"texto": "7 h 00 min", "promedio": None, "estado": None}


BASE = {"balancedLow": 41, "balancedUpper": 55}


@pytest.mark.parametrize("value,state,pos", [(34, "bajo", 0.167), (48, "normal", 0.5), (62, "alto", 0.833),
                                             (5, "bajo", 0.0), (200, "alto", 1.0)])
def test_hrv_state_and_position(value, state, pos):
    card = last_night({"hrv": [today_row("lastNightAvg", value, baseline=BASE)]}, TODAY)
    assert card["hrv"] == {"valor": value, "bajo": 41, "alto": 55, "estado": state, "pos": pos, "faltan": None}
    assert card["sueno"] is None and card["falta"] is None


def test_hrv_without_range_says_how_many_nights_are_left():
    rows = nights(2, "lastNightAvg", 50, phone_kind="sdnn") + nights(3, "lastNightAvg", 30, phone_kind="rmssd")
    hrv = last_night({"hrv": rows + [today_row("lastNightAvg", 48.2, phone_kind="sdnn")]}, TODAY)["hrv"]
    assert hrv == {"valor": 48, "bajo": None, "alto": None, "estado": None, "pos": None, "faltan": 5}


def test_watch_hrv_without_range_has_no_countdown():
    assert last_night({"hrv": [today_row("lastNightAvg", 48)]}, TODAY)["hrv"]["faltan"] is None


def test_nothing_for_last_night_is_no_card():
    assert last_night({"sleep": nights(9, "sleepTimeSeconds", 25000), "hrv": []}, TODAY) is None


def test_connection_without_any_night_asks_for_the_permission():
    assert last_night({"sleep": [], "hrv": [], "no_phone_nights": True}, TODAY) == {"sueno": None, "hrv": None, "falta": "permiso"}


def test_data_json_asks_for_the_permission_until_a_night_arrives(web_ctx):
    """The cached data.json must notice the new connection and then the first night."""
    from ayudas import nuevo
    uid, client = nuevo(web_ctx)
    assert client.get("/data.json").json()["anoche"] is None

    def add(row):
        with web_ctx.sesiones() as db:
            db.add(row)
            db.commit()
    add(ConexionFuente(usuario_id=uid, key_hash="x" * 64))
    assert client.get("/data.json").json()["anoche"] == {"sueno": None, "hrv": None, "falta": "permiso"}
    today = date.fromisoformat(client.get("/data.json").json()["generado"][:10])
    add(Noche(usuario_id=uid, fecha=today, fuente="apple", dormido_s=26400, vfc_ms=48.0, vfc_tipo="sdnn"))
    card = client.get("/data.json").json()["anoche"]
    assert card["sueno"]["texto"] == "7 h 20 min" and card["hrv"] == {
        "valor": 48, "bajo": None, "alto": None, "estado": None, "pos": None, "faltan": 7}


@pytest.mark.skipif(not shutil.which("node"), reason="sin node")
def test_site_paints_the_card(web_ctx):
    from test_pantallas_node import Mundo, pintar
    world = Mundo(web_ctx)
    _, client = world.persona("Datos", con_datos=True)
    answers = world.capturar(client)

    def paint(card, bridge=False):
        answers["/data.json"]["anoche"] = card
        setup = "window.AhiApp = { conectarReloj() {} }; renderHoy(datos); await asentar(40);"
        script = (setup if bridge else "") + """
const card = document.querySelector(".card.an");
return card && { text: card.textContent, dot: (card.querySelector(".an-punto") || { getAttribute: () => null }).getAttribute("style") };"""
        result = pintar(answers, ["#hoy"], guion=script)
        assert result["errores"] == [], "\n".join(result["errores"])[:3000]
        return result["guion"]

    shown = paint({"sueno": {"texto": "7 h 20 min", "promedio": "7 h 05 min", "estado": "normal"}, "falta": None,
                   "hrv": {"valor": 34, "bajo": 41, "alto": 55, "estado": "bajo", "pos": 0.167, "faltan": None}})
    for piece in ("Anoche", "7 h 20 min", "Tu promedio 7 h 05 min", "34 ms", "Más bajo que tu normal"):
        assert piece in shown["text"]
    assert shown["dot"] == "left:17%"
    early = paint({"sueno": None, "falta": None,
                   "hrv": {"valor": 48, "bajo": None, "alto": None, "estado": None, "pos": None, "faltan": 3}})
    assert "En 3 noches más" in early["text"] and early["dot"] is None
    assert paint(None) is None
    permission = {"sueno": None, "hrv": None, "falta": "permiso"}
    assert paint(permission) is None   # a browser has nothing to offer
    assert "Activa el permiso de sueño" in paint(permission, bridge=True)["text"]
