"""Viajes V2 (docs/PLAN_VIAJES.md): `ui.hoy_linea`, la línea de hoy de Viajes. Pura (`viaje_sencillo.linea_hoy`) y en el data.json."""
from test_web_interruptor import _cliente, _sesion
from web import viaje_sencillo


def _base(tipo="sesion", version="normal", km_est=5.0, minutos=40, easy=None):
    ses = {"id": "z2a", "minutes": minutos, **({"easy": {"minutes": easy}} if easy else {})}
    return {"hoy": {"tarjeta": {"tipo": tipo, "version": version, "sesion_id": "z2a", **({"sesion": ses} if tipo == "sesion" else {})}},
            "plan": {"semana_actual": 3, "semanas": [{"n": 2, "sessions": []}, {"n": 3, "sessions": [{"id": "z2a", "minutes": minutos, "km_est": km_est}]}]}}


PERSONAL = {"estado": "en_camino", "ruta": "Yucatán", "falta": {"lugar": "Chichén Itzá", "km": 3.0}}
GRUPO = {"estado": "en_camino", "grupo": "Los Madrugadores", "falta": {"lugar": "Uxmal", "km": 4.5}}


def test_toca_con_km_y_viajes():
    r = viaje_sencillo.linea_hoy(_base(km_est=2.5), {"estado": "en_camino", "falta": {"lugar": "X", "km": 9}}, [{**GRUPO, "falta": {"lugar": "Y", "km": 9}}])
    assert r == {"texto": "Hoy te toca 40 min · ≈ 2.5 km para tus 2 viajes", "estado": "toca"}


def test_toca_suave_un_viaje_y_proporcion():
    r = viaje_sencillo.linea_hoy(_base(version="suave", km_est=5.0, easy=20), {**PERSONAL, "falta": {"lugar": "X", "km": 9}}, [])
    assert r["texto"] == "Hoy te toca 20 min suaves · ≈ 2.5 km para tu viaje"


def test_toca_sin_viaje_ni_km():
    assert viaje_sencillo.linea_hoy(_base(), None, [])["texto"] == "Hoy te toca 40 min · ≈ 5 km"
    assert viaje_sencillo.linea_hoy(_base(km_est=None), None, [])["texto"] == "Hoy te toca 40 min"


def test_descanso_y_hecho_y_nada():
    assert viaje_sencillo.linea_hoy(_base(version="descanso"), PERSONAL, []) == {"texto": "Hoy descansas", "estado": "descanso"}
    for tipo in ("hecha_hoy", "otra", "completa"):
        assert viaje_sencillo.linea_hoy(_base(tipo=tipo), PERSONAL, []) == {"texto": "Listo por hoy ✓", "estado": "hecho"}
    for tipo in ("sin_plan", "pausa", "plan_terminado", "primera_sync"):
        assert viaje_sencillo.linea_hoy(_base(tipo=tipo), PERSONAL, []) is None


def test_llegada_personal_y_de_grupo():
    r = viaje_sencillo.linea_hoy(_base(km_est=5.0), PERSONAL, [])
    assert r["texto"].endswith("… y llegas a Chichén Itzá")
    r = viaje_sencillo.linea_hoy(_base(km_est=4.5), {**PERSONAL, "falta": {"lugar": "X", "km": 9}}, [GRUPO])
    assert r["texto"].endswith("… y Los Madrugadores llegan a Uxmal")
    assert "llega" not in viaje_sencillo.linea_hoy(_base(km_est=2.0), PERSONAL, [GRUPO])["texto"]


def test_llego_no_cuenta_y_en_ingles():
    assert "llega" not in viaje_sencillo.linea_hoy(_base(), {"estado": "llego"}, [])["texto"]
    assert viaje_sencillo.linea_hoy(_base(), PERSONAL, [], "en")["texto"].endswith("… and you reach Chichén Itzá")


def test_sin_interruptor_no_hay_hoy_linea(web_ctx):
    _, valor = _sesion(web_ctx, "normal2@ejemplo.com")
    assert "hoy_linea" not in _cliente(web_ctx, valor).get("/data.json").json()["ui"]


def test_con_interruptor_y_sin_plan_no_hay_hoy_linea(web_ctx):
    _, valor = _sesion(web_ctx, "jefe2@ejemplo.com", es_admin=True)
    assert "hoy_linea" not in _cliente(web_ctx, valor).get("/data.json").json()["ui"]
