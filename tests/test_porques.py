"""«¿Por qué?»: Python elige la lectura de cada parte; todo slug que pueda salir existe en Aprende; sin web no hay ligas."""
import re

import yaml
from ayudas import AHORA, CONFIG_FIXTURE, dar, fixture, listo

from dashboard import build, porques, validar
from plan import motor_v6

ROOT = build.ROOT
RUTA = re.compile(r"/aprende/([a-z0-9-]+)")


def _s(tipo="z2", pasos=None, **extra):
    return {"id": "x", "tipo": tipo, "steps": pasos or [{"kind": "run", "zone": "Z2"}], **extra}


TC = [{"kind": "repeat", "times": 3, "steps": [{"kind": "run", "zone": "Z2"}, {"kind": "walk", "zone": "Z1"}]}]


def test_cada_slug_existe_en_aprende():
    en_temas = {s for t in yaml.safe_load((ROOT / "aprende" / "temas.yaml").read_text())["temas"] for s in t["lecturas"]}
    assert set(porques.SLUGS) <= en_temas
    assert all((ROOT / "aprende" / "es" / f"{s}.yaml").is_file() for s in porques.SLUGS)
    # las constantes del módulo son exactamente las de SLUGS: ninguna lectura se emite sin estar en la lista
    constantes = {v for k, v in vars(porques).items() if k.isupper() and isinstance(v, str)}
    assert constantes == set(porques.SLUGS)


def test_lectura_de_cada_sesion():
    carga, f = {"n": 2, "kind": "carga"}, porques.slug_sesion
    assert f(_s(), carga) == "zona-2" and f(_s(), carga, "empezando") == "ir-despacio"
    assert f(_s(pasos=TC), carga, "empezando") == "trote-caminata"
    assert f(_s("larga", TC), carga) == "long-run"
    assert f(_s("calidad", calidad_tipo="intervalos"), carga) == "vo2max"
    assert f(_s("calidad", calidad_tipo="tempo_z3"), carga) == "calidad"
    assert f(_s("variada", [{"kind": "run", "zone": "Z3"}]), carga) == "calidad" and f(_s("variada"), carga) == "zona-2"
    assert f(_s(pasos=[{"kind": "walk", "zone": "Z1", "optional": True}, {"kind": "warmup", "zone": "Z1"}]), carga) == "zona-2"
    for semana in ({"n": 8, "kind": "taper"}, {"n": 9, "kind": "carrera"}, {"n": 3, "kind": "carga", "evento": "descarga_carrera"}):
        assert f(_s("larga"), semana) == "carrera" and f(_s(), semana, dia_carrera=True) == "dia-carrera"
    assert f(_s("larga", carrera=True), carga) == "carrera"


def test_dia_de_la_carrera_solo_en_la_semana_actual_y_a_un_dia():
    plan = {"semana_actual": 2, "semanas": [{"n": n, "kind": "carrera", "sessions": [_s()]} for n in (2, 3)]}
    for dias, esperado in ((None, "carrera"), (2, "carrera"), (1, "dia-carrera"), (0, "dia-carrera")):
        ses = porques.porques("/aprende", plan, dias)["sesiones"]
        assert ses == {"2/x": f"/aprende/{esperado}", "3/x": "/aprende/carrera"}
    assert porques.porques("/aprende", plan, 0, sin_plan=True)["sesiones"] == {}


def test_todo_plan_del_motor_sale_con_lecturas_conocidas():
    zonas = [("Z%d" % i, 90 + i * 15, 104 + i * 15) for i in range(1, 6)]
    vistos = set()
    for nivel, objetivo, meta in (("empezando", "base", None), ("base", "velocidad", None), ("corredor", "carrera", {"km": 10, "semanas_hasta": 12})):
        plan = motor_v6.generar_v6({"nivel": nivel, "dias": 3, "objetivo": objetivo, "inicio": "2026-01-05",
                                 **({"meta": {"tipo": "carrera", **meta}} if meta else {}),
                                 "evidencia": {"trote_continuo_min": 0 if nivel == "empezando" else 45, "promedio_min_semana": 150}})
        semanas = [build.convert_week(w, zonas) for w in plan["weeks"]]
        ses = porques.porques("/aprende", {"semanas": semanas, "nivel": plan["meta"]["nivel"]})["sesiones"]
        assert len(ses) == sum(len(w["sessions"]) for w in semanas)
        vistos |= {RUTA.fullmatch(v).group(1) for v in ses.values()}
    assert vistos <= set(porques.SLUGS) and {"long-run", "trote-caminata", "carrera"} <= vistos


def test_sin_web_no_hay_ligas_y_con_aprende_si():
    plan = build.load(ROOT / "plan" / "plan.example.json")
    local = build.build(fixture(), plan, CONFIG_FIXTURE, AHORA)
    assert "porques" not in local["ui"]
    web = build.build(fixture(), plan, {**CONFIG_FIXTURE, "aprende_url": "/aprende"}, AHORA)
    p = web["ui"]["porques"]
    assert p["semaforo"] == "/aprende/semaforo" and p["descarga"] == "/aprende/volumen" and p["zonas"] == "/aprende/zonas"
    assert set(p["sesiones"]) == {f"{w['n']}/{x['id']}" for w in web["plan"]["semanas"] for x in w["sessions"]}
    assert validar.problemas(web) == []


def test_validar_solo_deja_rutas_de_aprende():
    base = {"semaforo": "/aprende/semaforo", "zonas": "/aprende/zonas", "descarga": "/aprende/volumen", "sesiones": {"1/z2a": "/aprende/zona-2"}}
    malos = [{**base, "zonas": "https://ejemplo.com/x"}, {**base, "semaforo": "/salir"}, {**base, "otra": "/aprende/x"},
             {**base, "sesiones": {"1/z2a": "/aprende/../salir"}}, {**base, "sesiones": {"nombre": "/aprende/zona-2"}}, {**base, "sesiones": []}]
    es_malo = lambda p: "ui.porques no vale" in validar.problemas({"ui": {"porques": p}})   # noqa: E731
    assert not es_malo(base) and all(es_malo(p) for p in malos)


def test_la_web_manda_ligas_que_abren_y_el_coach_las_mismas(web_ctx):
    uid, atleta = listo(web_ctx, "atleta@x.com")
    _, coach = listo(web_ctx, "coach@x.com", con_plan=False)
    p = atleta.get("/data.json").json()["ui"]["porques"]
    urls = {p["semaforo"], p["zonas"], p["descarga"], *p["sesiones"].values()}
    assert p["sesiones"] and all(atleta.get(u, follow_redirects=False).status_code == 200 for u in urls)
    dar(atleta, "coach@x.com")
    assert coach.get(f"/a/{uid}/data.json").json()["ui"]["porques"] == p   # sin prefijo /a/<id>: Aprende es de quien mira
    for cl, pref in ((atleta, ""), (coach, f"/a/{uid}")):
        html = cl.get(f"{pref}/plan/acciones").text
        enfermo = html[html.index('id="enfermo"'):html.index('id="carrera"')]
        assert enfermo.count('href="/aprende/dolor"') == 1
    assert atleta.get("/aprende/dolor").status_code == 200
