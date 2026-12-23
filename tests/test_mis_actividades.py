"""«Mis actividades»: the engine pages and the /api/actividades routes."""
import json
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from ayudas import AHORA, CONFIG_FIXTURE, HOY, datos, enviar, fixture, listo

from dashboard import build, validar
from dashboard.construir.actividades import actividades_recientes, filas_por_dia, pagina_actividades
from web.modelos import Coach, Usuario

PLAN = build.load(build.ROOT / "plan" / "plan.example.json")


def act(n, day, kind="running", hour=8, minutes=30, km=5):
    return {"id": f"a{n}", "startTimeLocal": f"{day}T{hour:02d}:00:00", "activityType": {"typeKey": kind},
            "duration": minutes * 60, "distance": km * 1000}


def many():
    """70 days with activities: a run a day, a walk every third day and strength every fifth."""
    out = []
    for i in range(70):
        day = date(2026, 10, 1) - timedelta(days=i)
        out.append(act(f"r{i}", day))
        if i % 3 == 0:
            out.append(act(f"w{i}", day, "walking", hour=18))
        if i % 5 == 0:
            out.append(act(f"s{i}", day, "strength_training", hour=20))
    return out


def prepared(activities=None, history=None):
    data = fixture()
    if activities is not None:
        data = {**data, "activities": activities, "details": {}, "historial": history}
    ready = build.prepare(data, CONFIG_FIXTURE, AHORA.date())
    return ready.data, ready.config


def all_pages(data, config, tipo, minimo):
    pages, before = [], None
    while True:
        page = pagina_actividades(data, config, PLAN, tipo, before, minimo)
        pages.append(page)
        before = page["siguiente"]
        if before is None:
            return pages


def test_rows_equal_the_ones_of_semanas_hoy():
    out = build.build(fixture(), PLAN, CONFIG_FIXTURE, AHORA)
    days = {d["fecha"]: d["actividades"] for s in out["semanas_hoy"] for d in s["dias"] if d["actividades"]}
    assert days
    data, config = prepared()
    rows = filas_por_dia([date.fromisoformat(d) for d in days], data, config, PLAN)
    for day, expected in days.items():
        got = [{k: v for k, v in r.items() if k != "fecha"} for r in rows if r["fecha"] == day]
        assert got == expected[::-1]
    assert [r["fecha"] for r in rows] == sorted((r["fecha"] for r in rows), reverse=True)
    assert out["actividades_recientes"] == actividades_recientes(data, config, PLAN)
    assert len(out["actividades_recientes"]) == 3 and validar.problemas(out) == []


def test_pages_are_whole_days_and_nothing_is_lost_or_repeated():
    data, config = prepared(many())
    pages = all_pages(data, config, "todas", 10)
    rows = [r for p in pages for r in p["items"]]
    assert len(rows) == len(many()) and len(pages) > 3
    assert len({(r["fecha"], r["cat"]) for r in rows}) == len(rows)
    assert [r["fecha"] for r in rows] == sorted((r["fecha"] for r in rows), reverse=True)
    for page, following in zip(pages, pages[1:]):
        assert len(page["items"]) >= 10
        assert page["siguiente"] == page["items"][-1]["fecha"] > following["items"][0]["fecha"]
    day = [r["cat"] for r in rows if r["fecha"] == "2026-10-01"]
    assert day == ["crossfit", "caminar", "run"]   # newest first inside the day
    assert sum(m["n"] for m in pages[0]["meses"]) == len(rows)
    assert [m["mes"] for m in pages[0]["meses"]] == sorted((m["mes"] for m in pages[0]["meses"]), reverse=True)


def test_filters_by_type():
    data, config = prepared(many())
    for tipo, cat, total in (("correr", "run", 70), ("caminar", "caminar", 24), ("otras", "crossfit", 14)):
        pages = all_pages(data, config, tipo, 30)
        rows = [r for p in pages for r in p["items"]]
        assert {r["cat"] for r in rows} == {cat} and len(rows) == total
        assert sum(m["n"] for m in pages[0]["meses"]) == total


def test_old_runs_of_the_history_are_listed_once():
    recent = [act(1, "2026-11-02")]
    history = [{**recent[0], "distance": 5000}, act(2, "2024-03-10")]
    data, config = prepared(recent, history)
    page = pagina_actividades(data, config, PLAN, "todas", None)
    assert [r["fecha"] for r in page["items"]] == ["2026-11-02", "2024-03-10"] and page["siguiente"] is None
    assert page["meses"] == [{"mes": "2026-11", "n": 1}, {"mes": "2024-03", "n": 1}]


def test_without_data_it_is_empty():
    data, config = prepared([])
    assert pagina_actividades(data, config, PLAN, "todas", None) == {"items": [], "siguiente": None, "meses": []}
    assert actividades_recientes(data, config, PLAN) == []


def test_old_data_json_without_the_key_is_valid():
    out = build.build(fixture(), PLAN, CONFIG_FIXTURE, datetime(2026, 11, 4, 20, 0, tzinfo=ZoneInfo("America/Mexico_City")))
    out.pop("actividades_recientes")
    assert validar.problemas(out) == []
    assert validar.problemas({**out, "actividades_recientes": [{"cat": "run"}]})


def test_web_session_permissions_and_bad_parameters(web_ctx):
    uid, cl = listo(web_ctx)
    assert web_ctx.cliente().get("/api/actividades").status_code == 401
    stranger_id, stranger = listo(web_ctx, "b@x.com")
    assert stranger.get(f"/a/{uid}/api/actividades").status_code == 404
    with web_ctx.sesiones() as db:
        db.add(Coach(atleta_id=uid, coach_id=stranger_id))
        db.commit()
    enviar(cl, "/actividad/nueva", datos())
    assert len(stranger.get(f"/a/{uid}/api/actividades").json()["items"]) == 1
    assert stranger.get("/api/actividades").json()["items"] == []
    r = cl.get("/api/actividades?tipo=nada&antes=2026-13-99")
    assert r.status_code == 200 and len(r.json()["items"]) == 1 and r.headers["cache-control"] == "no-store"
    assert cl.get("/api/actividades?antes=ayer").status_code == 200


def test_web_owner_sees_everything_even_old_and_not_shared(web_ctx):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid).compartir_actividades = False
        db.commit()
    old = (HOY.date() - timedelta(weeks=60)).isoformat()
    enviar(cl, "/actividad/nueva", datos(fecha=old, nota="NOTA-SECRETA"))
    enviar(cl, "/actividad/nueva", datos(tipo="caminar"))
    page = cl.get("/api/actividades").json()
    assert [r["fecha"] for r in page["items"]] == ["2026-11-24", old]
    assert [r["fecha"] for r in cl.get("/api/actividades?tipo=correr").json()["items"]] == [old]
    assert cl.get("/api/actividades?antes=2026-11-24").json()["items"][0]["fecha"] == old
    assert validar.problemas_de_filas(page) == [] and "NOTA-SECRETA" not in json.dumps(page)
    data = cl.get("/data.json").json()
    assert data["ui"]["actividades_url"] == "/api/actividades"
    assert data["actividades_recientes"] == page["items"]


def test_an_old_run_also_noted_by_hand_shows_once():
    noted = {**act("m1", "2026-03-01", hour=12, minutes=31), "id": "m1", "manual": True}
    same_run = act("h1", "2026-03-01", hour=7, minutes=30)
    another_run = act("h2", "2026-03-01", hour=19, minutes=60)
    data, config = prepared([noted], [same_run, another_run])
    rows = pagina_actividades(data, config, PLAN, "todas", None)["items"]
    assert sorted(r["minutos"] for r in rows) == [31, 60]


def test_an_old_run_without_duration_does_not_break_the_list():
    broken = {**act("h1", "2026-03-01"), "duration": None}
    no_distance = {**act("h2", "2026-02-01"), "distance": None}
    data, config = prepared([], [broken, no_distance])
    rows = pagina_actividades(data, config, PLAN, "todas", None)["items"]
    assert [(r["fecha"], r["km"]) for r in rows] == [("2026-02-01", None)]
