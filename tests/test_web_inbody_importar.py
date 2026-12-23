"""G4 InBody: importar varias mediciones con vista previa y un solo deshacer."""
import html as _html
import re

from ayudas import csrf_de, nuevo
from web.modelos import Cambio, Coach, InBody

ENC = "Date,Weight(kg),Skeletal Muscle Mass(kg),Percent Body Fat(%),Visceral Fat Level(Level)"


def _csv(*filas):
    return ("\n".join([ENC, *filas]) + "\n").encode()


TRES = _csv("20261101080000,80,35,20,6", "20261108080000,79,35.2,19.5,6", "20261115080000,78.5,35.4,19,5")


def _subir(cl, datos, url="/cuerpo/subir"):
    tok = csrf_de(cl.get("/cuerpo").text)
    return cl.post(url, data={"csrf": tok}, files={"archivo": ("hoja.csv", datos)})


def _ocultos(r):
    ocultos = {k: _html.unescape(v) for k, v in re.findall(r'name="(payload|firma)" value="([^"]*)"', r.text)}
    return ocultos


def _confirmar(cl, r, url="/cuerpo/importar", **cambia):
    d = {"csrf": csrf_de(cl.get("/cuerpo").text), "bascula": "InBody 270", **_ocultos(r), **cambia}
    return cl.post(url, data=d)


def _guardadas(web_ctx, uid):
    with web_ctx.sesiones() as db:
        return {m.fecha: m.valores for m in db.query(InBody).filter_by(usuario_id=uid)}


def test_vista_previa_no_guarda_y_marca_estados(web_ctx):
    uid, cl = nuevo(web_ctx)
    with web_ctx.sesiones() as db:
        db.add(InBody(usuario_id=uid, fecha="2026-11-08", valores={"fecha": "2026-11-08", "peso_kg": 90, "pgc": 30, "mme_kg": 30}))
        db.commit()
    datos = _csv("20261101080000,80,35,20,6", "20261108080000,79,35.2,19.5,6", "20261115080000,78.5,,19,5")
    r = _subir(cl, datos)
    assert r.status_code == 200 and "1 nuevas, 1 se reemplazan" in r.text and "2026-11-08" in r.text
    assert "nueva" in r.text and "reemplaza" in r.text and "se omite" in r.text and "faltan peso, grasa o músculo" in r.text
    assert _guardadas(web_ctx, uid)["2026-11-08"]["peso_kg"] == 90 and len(_guardadas(web_ctx, uid)) == 1


def test_mismo_dia_queda_la_mas_tardia(web_ctx):
    uid, cl = nuevo(web_ctx)
    r = _subir(cl, _csv("20261101080000,80,35,20,6", "20261101190000,79,35,19,6", "20261102080000,78,35,19,6"))
    assert "2 nuevas, 0 se reemplazan" in r.text and "hora más tardía" in r.text and "hay otra más tarde ese día" in r.text
    _confirmar(cl, r)
    g = _guardadas(web_ctx, uid)
    assert g["2026-11-01"]["peso_kg"] == 79 and g["2026-11-01"]["hora"] == "19:00"


def test_confirmar_un_solo_cambio_y_deshacer(web_ctx):
    uid, cl = nuevo(web_ctx)
    with web_ctx.sesiones() as db:
        db.add(InBody(usuario_id=uid, fecha="2026-11-08", valores={"fecha": "2026-11-08", "peso_kg": 90, "pgc": 30, "mme_kg": 30, "nota": "x"}))
        db.commit()
    r = _subir(cl, TRES)
    c = _confirmar(cl, r)
    assert c.status_code == 303 and c.headers["location"].endswith("/cuerpo?ok=importadas&n=3")
    g = _guardadas(web_ctx, uid)
    assert set(g) == {"2026-11-01", "2026-11-08", "2026-11-15"} and g["2026-11-08"]["peso_kg"] == 79
    assert g["2026-11-08"]["nota"] == "x" and g["2026-11-01"]["origen"] == "csv"   # conserva lo que el CSV no trae
    with web_ctx.sesiones() as db:
        cambios = db.query(Cambio).filter_by(atleta_id=uid).all()
        assert len(cambios) == 1 and "Importó 3 mediciones" in cambios[0].descripcion and "1 reemplazadas" in cambios[0].descripcion
        cid = cambios[0].id
    d = cl.post(f"/historial/{cid}/deshacer", data={"csrf": csrf_de(cl.get("/historial").text)})
    assert d.status_code in (200, 303)
    g = _guardadas(web_ctx, uid)
    assert set(g) == {"2026-11-08"} and g["2026-11-08"]["peso_kg"] == 90


def test_datos_alterados_o_sin_firma_se_rechazan(web_ctx):
    uid, cl = nuevo(web_ctx)
    r = _subir(cl, TRES)
    o = _ocultos(r)
    assert _confirmar(cl, r, payload=o["payload"].replace("80", "81", 1)).status_code == 400
    assert _confirmar(cl, r, firma="0" * 64).status_code == 400
    assert cl.post("/cuerpo/importar", data={"csrf": csrf_de(r.text)}).status_code == 400
    assert _guardadas(web_ctx, uid) == {}


def test_firma_de_otra_persona_no_sirve(web_ctx):
    uid_a, cl_a = nuevo(web_ctx, "a@x.com")
    uid_b, cl_b = nuevo(web_ctx, "b@x.com")
    r = _subir(cl_a, TRES)
    assert _confirmar(cl_b, r).status_code == 400
    assert _guardadas(web_ctx, uid_b) == {}


def test_una_sola_medicion_sigue_el_formulario(web_ctx):
    uid, cl = nuevo(web_ctx)
    r = _subir(cl, _csv("20261101080000,80,35,20,6", "20261102080000,80,,20,6"))
    assert 'value="2026-11-01"' in r.text and 'action="/cuerpo/importar"' not in r.text


def test_valores_fuera_de_rango_se_omiten_al_confirmar(web_ctx):
    uid, cl = nuevo(web_ctx)
    r = _subir(cl, _csv("20261101080000,80,35,20,6", "20261102080000,81,35,21,6", "20261103080000,82,35,22,6"))
    assert "3 nuevas" in r.text
    _confirmar(cl, r)
    assert len(_guardadas(web_ctx, uid)) == 3


def test_coach_con_permiso_y_sin_permiso(web_ctx):
    uid_a, cl_a = nuevo(web_ctx, "a@x.com")
    uid_c, cl_c = nuevo(web_ctx, "coach@x.com")
    uid_b, cl_b = nuevo(web_ctx, "b@x.com")
    with web_ctx.sesiones() as db:
        db.add(Coach(atleta_id=uid_a, coach_id=uid_c))
        db.commit()
    r = _subir(cl_c, TRES, url=f"/a/{uid_a}/cuerpo/subir")
    assert f'action="/a/{uid_a}/cuerpo/importar"' in r.text
    assert _confirmar(cl_c, r, url=f"/a/{uid_a}/cuerpo/importar").status_code == 303
    assert len(_guardadas(web_ctx, uid_a)) == 3
    assert _subir(cl_b, TRES, url=f"/a/{uid_a}/cuerpo/subir").status_code == 404
    assert _confirmar(cl_b, r, url=f"/a/{uid_a}/cuerpo/importar").status_code == 404


def test_csrf_obligatorio(web_ctx):
    uid, cl = nuevo(web_ctx)
    r = _subir(cl, TRES)
    assert cl.post("/cuerpo/importar", data=_ocultos(r)).status_code == 403
