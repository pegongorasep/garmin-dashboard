"""Sources F3b: optional heart-rate step at first start, the same fields in «Mis zonas», and the one-time max-HR hint."""
import copy
from pathlib import Path
from datetime import date, datetime

from dashboard import build
from dashboard.ajustes import normalizar_config
from dashboard.metricas import zonas as mz
from ayudas import crear_usuario, csrf_de, entrar, listo
from web.modelos import Ajustes, AvisoOculto, Usuario
from test_fuentes_zonas import PLAN, _crudo
from test_web_perfil import enviar as enviar_perfil, usuario_sin_nombre

HOY = datetime(2026, 12, 16, 9, 0)
ANIO_MAX = date.today().year - 10


def paso(cl, **campos):
    return cl.post("/fc/inicio", data={"csrf": csrf_de(cl.get("/fc/inicio").text), **campos})


def crudo(ctx, uid):
    """The saved ajustes, or None when the person has none."""
    with ctx.sesiones() as db:
        fila = db.get(Ajustes, uid)
        return copy.deepcopy(fila.config) if fila else None


def sin_ajustes(ctx, correo="n@x.com"):
    uid = crear_usuario(ctx, correo)
    return uid, entrar(ctx, ctx.cliente(), correo)


def perfil_de(ctx, uid):
    return (crudo(ctx, uid) or {}).get("perfil") or {}


# ---- registration step ----

def test_registration_skips_the_step_and_saving_it_goes_on_to_install(web_ctx):
    uid, cl = usuario_sin_nombre(web_ctx)
    assert enviar_perfil(cl).headers["location"] == "/instalar?siguiente=/"
    html = cl.get("/fc/inicio").text
    assert "Ahora no" in html and "frecuencia cardiaca" in html and 'name="anio_nacimiento"' in html
    assert "¿Sabes tu pulso máximo?" in html and "no pasa nada" in html
    assert "<details" in html and "<details class=\"cuerpo-mas\" open" not in html   # the max/resting block is closed by default
    r = paso(cl, anio_nacimiento="1990", fc_max="188", fc_reposo="55")
    assert r.status_code == 303 and r.headers["location"] == "/instalar?siguiente=/"
    p = perfil_de(web_ctx, uid)
    assert (p["anio_nacimiento"], p["fc_max"], p["fc_reposo"]) == (1990, 188, 55)
    cfg = normalizar_config(crudo(web_ctx, uid))
    assert cfg["anio_nacimiento"] == 1990 and cfg["fc_max_escrita"] == 188 and cfg["fc_reposo_escrita"] == 55


def test_registration_birth_year_only_and_saltar(web_ctx):
    uid, cl = usuario_sin_nombre(web_ctx, "a@x.com")
    enviar_perfil(cl)
    assert paso(cl, anio_nacimiento="1985", fc_max="", fc_reposo="").status_code == 303
    p = perfil_de(web_ctx, uid)
    assert p["anio_nacimiento"] == 1985 and p["fc_max"] == 190   # 190 = the engine's own default, not typed
    assert normalizar_config(crudo(web_ctx, uid))["fc_max_escrita"] is None
    uid2, cl2 = usuario_sin_nombre(web_ctx, "b@x.com")
    enviar_perfil(cl2)
    r = paso(cl2, saltar="1", anio_nacimiento="1990")   # Saltar ignores what was typed
    assert r.status_code == 303 and r.headers["location"] == "/instalar?siguiente=/"
    assert crudo(web_ctx, uid2) is None
    r = paso(cl2, anio_nacimiento="", fc_max="", fc_reposo="")   # all blank = nothing given
    assert r.status_code == 303 and crudo(web_ctx, uid2) is None


def test_registration_range_validation(web_ctx):
    uid, cl = usuario_sin_nombre(web_ctx)
    enviar_perfil(cl)
    for malo in ({"anio_nacimiento": "1919"}, {"anio_nacimiento": str(ANIO_MAX + 1)}, {"anio_nacimiento": "abc"},
                 {"fc_max": "119"}, {"fc_max": "231"}, {"fc_reposo": "29"}, {"fc_reposo": "111"},
                 {"fc_max": "150", "fc_reposo": "150"}):
        r = paso(cl, **malo)
        assert r.status_code == 400 and "error-t" in r.text, malo
    assert crudo(web_ctx, uid) is None
    assert paso(cl, anio_nacimiento="1920", fc_max="230", fc_reposo="30").status_code == 303
    assert paso(cl, anio_nacimiento=str(ANIO_MAX)).status_code == 303


def test_step_needs_login_and_csrf(web_ctx):
    assert web_ctx.cliente().get("/fc/inicio").headers["location"] == "/entrar"
    uid, cl = sin_ajustes(web_ctx)
    assert cl.post("/fc/inicio", data={"fc_max": "180"}).status_code == 403
    assert crudo(web_ctx, uid) is None


# ---- Mis zonas ----

def test_settings_edit_and_clear(web_ctx):
    uid, cl = listo(web_ctx)
    url = "/ajustes/zonas/fc"
    assert 'name="anio_nacimiento"' in cl.get("/ajustes/zonas").text
    assert cl.post(url, data={"anio_nacimiento": "1990"}).status_code == 403
    tk = lambda: csrf_de(cl.get("/ajustes/zonas").text)
    r = cl.post(url, data={"csrf": tk(), "anio_nacimiento": "1990", "fc_max": "185", "fc_reposo": "52"})
    assert r.status_code == 303 and r.headers["location"] == "/ajustes/zonas?ok=1"
    p = perfil_de(web_ctx, uid)
    assert (p["anio_nacimiento"], p["fc_max"], p["fc_reposo"]) == (1990, 185, 52)
    html = cl.get("/ajustes/zonas").text
    assert 'value="1990"' in html and 'value="185"' in html and 'value="52"' in html
    assert cl.post(url, data={"csrf": tk(), "anio_nacimiento": "1990", "fc_max": "185", "fc_reposo": "52"}).headers["location"].endswith("ok=sin")
    bad = cl.post(url, data={"csrf": tk(), "anio_nacimiento": "1800", "fc_max": "185", "fc_reposo": ""})
    assert bad.status_code == 400 and 'value="1800"' in bad.text and perfil_de(web_ctx, uid)["anio_nacimiento"] == 1990
    assert cl.post(url, data={"csrf": tk(), "anio_nacimiento": "", "fc_max": "", "fc_reposo": ""}).status_code == 303
    p = perfil_de(web_ctx, uid)
    assert "anio_nacimiento" not in p and "fc_reposo" not in p and "fc_max" not in p and p["edad"] == 29   # nothing typed left


def test_settings_keeps_a_typed_zones_method_in_step(web_ctx):
    uid, cl = listo(web_ctx)
    cl.post("/ajustes/zonas", data={"csrf": csrf_de(cl.get("/ajustes/zonas").text), "metodo": "reserva", "fc_max": "185", "fc_reposo": "52"})
    cl.post("/ajustes/zonas/fc", data={"csrf": csrf_de(cl.get("/ajustes/zonas").text), "fc_max": "190", "fc_reposo": "50"})
    assert perfil_de(web_ctx, uid)["zonas"] == {"metodo": "reserva", "fc_max": 190, "fc_reposo": 50}


def test_settings_of_another_person_is_not_reachable(web_ctx):
    uid, cl = listo(web_ctx)
    otro = crear_usuario(web_ctx, "otro@x.com")
    tk = csrf_de(cl.get("/ajustes/zonas").text)
    assert cl.post(f"/a/{otro}/ajustes/zonas/fc", data={"csrf": tk, "fc_max": "180"}).status_code == 404
    assert cl.post(f"/a/{otro}/ajustes/fc-max/aceptar", data={"csrf": tk, "valor": "195"}).status_code == 404
    assert crudo(web_ctx, otro) is None


# ---- the hint ----

def _corrida(samples, dia="2026-12-15", edad=30, extra=None):
    act = {"id": "m1", "manual": True, "es_carrera": False, "startTimeLocal": f"{dia}T12:00:00", "activityType": {"typeKey": "running"},
           "distance": 5000, "duration": 1800}
    data = {"daily_summaries": [], "sleep": [], "hrv": [], "activities": [act], "details": {"m1": {"fc_muestras": samples}}, "hr_zones": [],
            "meta": {}, "historial": None, "inbody": None}
    cfg = normalizar_config(_crudo(**({"edad": edad} if edad else {}), **(extra or {})))
    return build.build(data, PLAN, {**cfg, "garmin_conectado": False}, HOY)["ui"]


def _lecturas(base=150, pico=None, largo=3):
    xs = [[i * 12, base] for i in range(60)]
    for i in range(largo):
        xs[30 + i][1] = pico
    return xs if pico else xs


def test_sustained_max_above_the_one_in_use_suggests_it():
    assert _corrida(_lecturas(pico=192))["sugerir_fc_max"] == {"valor": 192}   # Tanaka at 30 = 187; 192 >= 190
    assert "sugerir_fc_max" not in _corrida(_lecturas(pico=189))               # only +2
    assert _corrida(_lecturas(pico=190))["sugerir_fc_max"] == {"valor": 190}   # exactly +3


def test_a_single_spike_or_two_samples_do_not_count():
    assert "sugerir_fc_max" not in _corrida(_lecturas(pico=205, largo=1))
    assert "sugerir_fc_max" not in _corrida(_lecturas(pico=205, largo=2))
    assert _corrida(_lecturas(pico=205, largo=3))["sugerir_fc_max"] == {"valor": 205}
    # 30 seconds also counts: two samples 30 s apart
    dos = [[0, 150], [60, 150], [100, 200], [130, 200], [200, 150]]
    assert _corrida(dos)["sugerir_fc_max"] == {"valor": 200}


def test_declined_value_is_not_asked_again_but_a_higher_one_is():
    assert "sugerir_fc_max" not in _corrida(_lecturas(pico=192), extra={"fc_max_rechazada": 192})
    assert "sugerir_fc_max" not in _corrida(_lecturas(pico=192), extra={"fc_max_rechazada": 195})
    assert _corrida(_lecturas(pico=195), extra={"fc_max_rechazada": 192})["sugerir_fc_max"] == {"valor": 195}


def test_hint_uses_the_typed_max_and_skips_other_cases():
    assert "sugerir_fc_max" not in _corrida(_lecturas(pico=192), extra={"fc_max": 195})
    assert _corrida(_lecturas(pico=192), edad=None, extra={"fc_max": 180})["sugerir_fc_max"] == {"valor": 192}
    assert "sugerir_fc_max" not in _corrida(_lecturas(pico=192), edad=None, extra={"fc_max": 190})   # no max in use at all (190 is the factory one)
    reserva = {"zonas": {"metodo": "reserva", "fc_max": 180, "fc_reposo": 50}, "fc_max": 180}
    assert "sugerir_fc_max" not in _corrida(_lecturas(pico=192), edad=None, extra=reserva)   # a typed method already has the max
    assert "sugerir_fc_max" not in _corrida(_lecturas(pico=192), dia="2026-11-20")           # older than 14 days


def test_hint_never_for_garmin_connected_people():
    cfg = normalizar_config(_crudo(edad=30))
    act = {"id": 1, "es_carrera": False, "startTimeLocal": "2026-12-15T12:00:00", "activityType": {"typeKey": "running"}, "distance": 5000, "duration": 1800}
    assert mz.sugerir_fc_max({**cfg, "garmin_conectado": True}, [act], {"1": {"fc_muestras": _lecturas(pico=200)}}, date(2026, 12, 16), None, None) is None
    assert mz.sugerir_fc_max({**cfg, "garmin_conectado": False}, [act], {"1": {"fc_muestras": _lecturas(pico=200)}}, date(2026, 12, 16), None, [("Z1", 1, 2)]) is None
    assert mz.sugerir_fc_max({**cfg, "garmin_conectado": False}, [act], {"1": {"fc_muestras": _lecturas(pico=200)}}, date(2026, 12, 16), None, None) == 200


def test_garmin_serie_counts_too():
    cfg = normalizar_config(_crudo(edad=30))
    act = {"id": 7, "es_carrera": False, "startTimeLocal": "2026-12-15T12:00:00", "activityType": {"typeKey": "running"}, "distance": 5000, "duration": 1800}
    serie = [[i, i * 3, 150 if i not in (10, 11, 12) else 195] for i in range(40)]
    assert mz.sugerir_fc_max({**cfg, "garmin_conectado": False}, [act], {"7": {"serie": serie}}, date(2026, 12, 16), None, None) == 195


def test_hint_in_the_engine_output_has_only_the_value():
    ui = _corrida(_lecturas(pico=192))
    assert ui["sugerir_fc_max"] == {"valor": 192} and ui.get("fc_max_url") is None   # the engine alone has no url


def test_accept_and_decline_routes(web_ctx):
    uid, cl = sin_ajustes(web_ctx)
    pag = lambda: csrf_de(cl.get("/ajustes/zonas").text)
    assert cl.post("/ajustes/fc-max/aceptar", data={"valor": "192"}).status_code == 403   # CSRF
    assert crudo(web_ctx, uid) is None
    r = cl.post("/ajustes/fc-max/rechazar", data={"csrf": pag(), "valor": "192"})
    assert r.status_code == 303 and perfil_de(web_ctx, uid)["fc_max_rechazada"] == 192
    assert normalizar_config(crudo(web_ctx, uid))["fc_max_rechazada"] == 192
    r = cl.post("/ajustes/fc-max/aceptar", data={"csrf": pag(), "valor": "195"})
    assert r.status_code == 303 and perfil_de(web_ctx, uid)["fc_max"] == 195
    assert normalizar_config(crudo(web_ctx, uid))["fc_max_escrita"] == 195
    for malo in ("abc", "50", "999", ""):
        assert cl.post("/ajustes/fc-max/aceptar", data={"csrf": pag(), "valor": malo}).status_code == 303
    assert perfil_de(web_ctx, uid)["fc_max"] == 195


def test_decline_without_settings_creates_them_without_a_plan(web_ctx):
    uid, cl = sin_ajustes(web_ctx)
    assert crudo(web_ctx, uid) is None
    cl.post("/ajustes/fc-max/rechazar", data={"csrf": csrf_de(cl.get("/ajustes/zonas").text), "valor": "200"})
    assert perfil_de(web_ctx, uid)["fc_max_rechazada"] == 200
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, uid).sin_plan is True


def test_config_exposes_the_urls_to_the_site(web_ctx):
    uid, cl = listo(web_ctx)
    ui = cl.get("/data.json").json()["ui"]
    assert ui["fc_max_url"] == "/ajustes/fc-max" and "sugerir_fc_max" not in ui


# ---- the one-time question in Entreno ----

def _avisos(cl):
    ui = cl.get("/data.json").json()["ui"]
    return ui, ui.get("avisos", {})


def test_new_account_reaches_today_without_the_step_and_the_question_shows_once(web_ctx):
    uid, cl = usuario_sin_nombre(web_ctx, "q@x.com")
    r = enviar_perfil(cl)
    assert r.headers["location"] == "/instalar?siguiente=/"   # never through /fc/inicio
    assert cl.get("/").status_code == 200
    ui, avisos = _avisos(cl)
    assert ui["pedir_nacimiento"] is True and ui["fc_inicio_url"] == "/fc/inicio?desde=entreno"
    assert "pedir_pulso" in avisos
    # «Ahora no» = the generic one-time dismissal, stored in avisos_ocultos (no migration)
    r = cl.post("/avisos/ocultar", data={"csrf": csrf_de(cl.get("/ajustes/zonas").text), "id": "pedir_pulso", "huella": avisos["pedir_pulso"]})
    assert r.status_code == 200
    with web_ctx.sesiones() as db:
        assert db.get(AvisoOculto, (uid, "pedir_pulso")).huella == avisos["pedir_pulso"]
    app = cl.get("/").text
    assert "pedir_pulso" in app and avisos["pedir_pulso"] in app   # the page hands the dismissal to the JS, so it never paints again
    # the one-time question is calm: neutral variant, never the warning colour or the «!» badge
    pedir = next(l for l in (Path(__file__).resolve().parent.parent / "site" / "app.js").read_text().splitlines() if 'avisoCerrable("pedir_pulso"' in l)
    assert '"suave"' in pedir and "warn" not in pedir and '"!"' not in pedir


def test_the_question_is_not_offered_to_someone_with_a_birth_year(web_ctx):
    uid, cl = listo(web_ctx)
    cl.post("/ajustes/zonas/fc", data={"csrf": csrf_de(cl.get("/ajustes/zonas").text), "anio_nacimiento": "1990", "fc_max": "", "fc_reposo": ""})
    ui, avisos = _avisos(cl)
    assert ui["pedir_nacimiento"] is False and "pedir_pulso" not in avisos


def test_the_question_page_returns_to_the_app_from_entreno_and_hides_resting_with_the_watch(web_ctx, monkeypatch):
    uid, cl = listo(web_ctx)
    html = cl.get("/fc/inicio?desde=entreno").text
    assert 'name="desde" value="entreno"' in html and 'name="fc_reposo"' in html
    r = cl.post("/fc/inicio", data={"csrf": csrf_de(html), "desde": "entreno", "anio_nacimiento": "1990"})
    assert r.status_code == 303 and r.headers["location"] == "/"
    r = cl.post("/fc/inicio", data={"csrf": csrf_de(html), "desde": "entreno", "saltar": "1"})
    assert r.headers["location"] == "/"
    from web import zonas_web
    monkeypatch.setattr(zonas_web, "zonas_de_garmin", lambda db, atleta: [1])
    assert 'name="fc_reposo"' not in cl.get("/fc/inicio").text
