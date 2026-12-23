"""InBody never fails silently: what is saved shows in Progreso > Cuerpo, and an upload that does not work says what happened."""
import copy
import io

from openpyxl import Workbook

from ayudas import CONFIG, csrf_de, nuevo
from web import cuerpo_importar, inbody_haiku
from web.inbody_haiku import lecturas_del_mes
from web.modelos import Ajustes, InBody

MEASUREMENT = {"fecha": "2026-11-20", "peso_kg": "80", "pgc": "20", "mme_kg": "35", "bascula": "InBody 270"}
HEADER = "Date,Weight(kg),Skeletal Muscle Mass(kg),Percent Body Fat(%)\n"
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 40


def _add(cl):
    data = {"csrf": csrf_de(cl.get("/cuerpo").text), **MEASUREMENT}
    return cl.post("/cuerpo/nuevo", data=data, follow_redirects=False)


def _upload(cl, content, name="h.csv"):
    if isinstance(content, str):
        content = content.encode()
    return cl.post("/cuerpo/subir", data={"csrf": csrf_de(cl.get("/cuerpo").text)}, files={"archivo": (name, content)})


def _saved(web_ctx, uid):
    with web_ctx.sesiones() as db:
        return db.query(InBody).filter_by(usuario_id=uid).count()


def test_measurement_shows_even_if_the_old_switch_was_off(web_ctx):
    uid, cl = nuevo(web_ctx)
    with web_ctx.sesiones() as db:
        db.add(Ajustes(usuario_id=uid, config={**copy.deepcopy(CONFIG), "inbody": False}))
        db.commit()
    assert _add(cl).status_code == 303
    body = cl.get("/data.json").json()
    assert len(body["composicion"]["mediciones"]) == 1 and body["ui"]["cuerpo_nuevo"] == "/cuerpo/nuevo"
    assert 'name="inbody"' not in cl.get("/ajustes").text


def test_measurement_still_shows_after_saving_my_zones(web_ctx):
    uid, cl = nuevo(web_ctx)
    assert _add(cl).status_code == 303
    data = {"csrf": csrf_de(cl.get("/ajustes/zonas").text), "metodo": "edad", "edad": "40"}
    assert cl.post("/ajustes/zonas", data=data, follow_redirects=False).status_code == 303
    assert len(cl.get("/data.json").json()["composicion"]["mediciones"]) == 1


def test_good_rows_survive_when_the_newest_one_is_incomplete(web_ctx):
    uid, cl = nuevo(web_ctx)
    page = _upload(cl, HEADER + "2026-10-01,80,35,20\n2026-10-10,79,35,19\n2026-11-01,-,35,-\n").text
    assert "Importar 2 mediciones" in page and "No se van a importar: 1" in page


def test_file_with_one_good_row_says_what_was_left_out(web_ctx):
    uid, cl = nuevo(web_ctx)
    page = _upload(cl, HEADER + "2026-10-01,80,35,20\n2026-11-01,-,35,-\n").text
    assert 'value="2026-10-01"' in page
    assert "No se pueden usar 1 de las 2 mediciones" in page and "faltan peso, grasa o músculo: 1" in page


def test_missing_required_fields_are_named(web_ctx):
    uid, cl = nuevo(web_ctx)
    book = Workbook()
    book.active.append(["Weight", 80.5])
    out = io.BytesIO()
    book.save(out)
    page = _upload(cl, out.getvalue(), "h.xlsx").text
    assert "No encontramos: " in page and _saved(web_ctx, uid) == 0


def test_reading_service_down_says_so_and_does_not_spend_a_reading(web_ctx, monkeypatch):
    uid, cl = nuevo(web_ctx)
    web_ctx.app.state.settings.anthropic_api_key = "k"
    monkeypatch.setattr(inbody_haiku, "leer_imagen", lambda *a, **k: {"_fallo": True})
    page = _upload(cl, PNG, "f.png").text
    assert "el servicio no respondió" in page and 'role="alert"' in page
    with web_ctx.sesiones() as db:
        assert lecturas_del_mes(db, uid) == 0


def test_unreadable_photo_says_nothing_was_saved(web_ctx, monkeypatch):
    uid, cl = nuevo(web_ctx)
    web_ctx.app.state.settings.anthropic_api_key = "k"
    monkeypatch.setattr(inbody_haiku, "leer_imagen", lambda *a, **k: {})
    page = _upload(cl, PNG, "f.png").text
    assert "No pudimos leer esta hoja y no se guardó nada" in page and 'role="alert"' in page


def test_rows_over_the_limit_are_reported(monkeypatch):
    monkeypatch.setattr(cuerpo_importar, "MAX_FILAS", 2)
    row = {"peso_kg": 80, "pgc": 20, "mme_kg": 35, "bascula": "InBody 270"}
    plan = cuerpo_importar.preparar([{**row, "fecha": f"2026-10-0{d}"} for d in (1, 2, 3)], [])
    assert plan["sobran"] == 1 and len(plan["lote"]) == 2
