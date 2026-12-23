"""The server sends the sync config (`fuentes`) to the apps (docs/PLAN_APP_OBEDECE.md phase 1)."""
from ayudas import listo
from web.sources import config

from test_web_sources import act, body, send   # noqa: F401

KEYS = {"activa", "releer", "diagnostico", "max_dias_releer", "lote", "cada_min", "fc_min", "fc_max", "extras"}


def test_config_shape_and_values():
    c = config.fuentes()
    assert set(c) == KEYS
    assert c["activa"] is True
    assert c["releer"] == {"id": config.RESCAN_ID, "dias": config.RESCAN_DAYS} == {"id": 1, "dias": 30}
    assert c["diagnostico"] == {"id": 0}
    assert c["extras"] == []
    c["extras"].append("x")   # a caller changing its copy never changes the next answer
    assert config.fuentes()["extras"] == []


def test_config_inside_the_app_clamp_ranges():
    c = config.fuentes()
    assert 1 <= c["releer"]["dias"] <= 90 and 1 <= c["max_dias_releer"] <= 90
    assert 1 <= c["lote"] <= 50
    assert 15 <= c["cada_min"] <= 1440
    assert 20 <= c["fc_min"] < c["fc_max"] <= 260
    assert isinstance(c["extras"], list) and len(c["extras"]) <= 20
    assert all(isinstance(x, str) and 0 < len(x) <= 60 for x in c["extras"])


def test_version_answer_carries_fuentes(web_ctx):
    r = web_ctx.cliente().get("/api/app/version?plataforma=ios&build=1").json()
    assert r["fuentes"] == config.fuentes()
    assert r["releer"] == r["fuentes"]["releer"]


def test_every_upload_answer_carries_fuentes(web_ctx):
    uid, cl = listo(web_ctx)
    for payload in (body(act()), {"fuente": "hc", "diagnostico": {"android": 34}}, {"fuente": "hc"}):
        r = send(cl, payload).json()
        assert r["fuentes"] == config.fuentes()
        assert r["releer"] == r["fuentes"]["releer"]
