"""U7: the manual forms («Log a walk», «Log an activity») ask for miles when the account is in miles and store meters."""
from ayudas import csrf_de, listo
from web import manual
from web.modelos import ActividadManual, Usuario


def en_millas(ctx, uid, cl):
    with ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        u.unidades, u.idioma = "mi", "en"
        db.commit()
    cl.cookies.set("idioma", "en")


def filas(ctx, uid):
    with ctx.sesiones() as db:
        return [(f.tipo, f.distancia_m) for f in manual.de_persona(db, uid)]


def test_validar_converts_miles_to_meters():
    from datetime import date
    base = {"tipo": "correr", "fecha": "2026-11-24", "distancia": "3.1", "tiempo": "30:00"}
    datos, errores = manual.validar(base, date(2026, 11, 25), unidades="mi")
    assert errores == {} and datos["distancia_m"] == 4989       # 3.1 mi
    datos, _ = manual.validar(base, date(2026, 11, 25))
    assert datos["distancia_m"] == 3100                          # km by default
    datos, _ = manual.validar({**base, "tipo": "natacion", "distancia": "800"}, date(2026, 11, 25), unidades="mi")
    assert datos["distancia_m"] == 800                           # swimming stays in meters
    _, errores = manual.validar({**base, "distancia": "700"}, date(2026, 11, 25), unidades="mi")
    assert errores == {"distancia": "web.manual.err.distancia"}  # over 1,000 km


def test_walk_form_asks_miles_and_saves_meters(web_ctx):
    uid, cl = listo(web_ctx)
    en_millas(web_ctx, uid, cl)
    page = cl.get("/caminata/nueva").text
    assert "How many miles?" in page and "kilometers" not in page.lower()
    r = cl.post("/caminata/nueva", data={"csrf": csrf_de(page), "dia": "hoy", "km": "2", "h": "0", "min": "40"}, follow_redirects=False)
    assert r.status_code == 303 and filas(web_ctx, uid) == [("caminar", 3219)]
    r = cl.post("/caminata/nueva", data={"csrf": csrf_de(page), "dia": "hoy", "km": "70", "h": "20", "min": "0"})
    assert r.status_code == 400 and "miles" in r.text.lower()   # 70 mi are 112 km: over the limit, said in miles


def test_activity_form_label_and_edit_shows_miles(web_ctx):
    uid, cl = listo(web_ctx)
    en_millas(web_ctx, uid, cl)
    page = cl.get("/actividad/nueva").text
    assert 'id="act-unidad">mi<' in page and 'data-km="mi"' in page
    r = cl.post("/actividad/nueva", data={"csrf": csrf_de(page), "tipo": "correr", "fecha": "2026-11-24", "distancia": "3.1",
                                          "tiempo": "30:00"}, follow_redirects=False)
    assert r.status_code == 303 and filas(web_ctx, uid) == [("correr", 4989)]
    with web_ctx.sesiones() as db:
        fila_id = db.query(ActividadManual).one().id
    edit = cl.get(f"/actividad/{fila_id}").text
    assert 'name="distancia" value="3.1"' in edit
    km = cl.get("/data.json").json()["ui"]["distancia"]
    assert km == "mi"


def test_km_accounts_unchanged(web_ctx):
    uid, cl = listo(web_ctx)
    page = cl.get("/caminata/nueva").text
    assert "kilómetros" in page.lower() or "kilometers" in page.lower()
    assert 'data-km="km"' in cl.get("/actividad/nueva").text


def test_settings_hub_points_an_english_account_to_miles_until_it_chooses(web_ctx):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid).idioma = "en"
        db.commit()
    cl.cookies.set("idioma", "en")
    assert "Switch to miles" in cl.get("/ajustes/inicio").text           # never chose: km stay, the row is pointed at
    assert "stay in kilometers" not in cl.get("/ajustes").text           # the old note is gone
    cl.post("/unidades", data={"csrf": csrf_de(cl.get("/ajustes").text), "unidades": "km"})
    assert "Switch to miles" not in cl.get("/ajustes/inicio").text        # an explicit choice (even km) ends the hint
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid).idioma = "es"
        db.commit()
    cl.cookies.set("idioma", "es")
