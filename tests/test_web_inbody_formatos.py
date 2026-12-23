"""Formatos vistos (datos que el catálogo no conoce) (tabla, aviso, correo al admin, /admin, cuenta)."""
import io
import json
import zipfile

import sqlalchemy as sa

from ayudas import csrf_de, listo, nuevo
from web import formatos
from web.modelos import FormatoVisto, Usuario

CSV = (b"Date,Measurement device.,Weight(kg),Percent Body Fat(%),Skeletal Muscle Mass(kg),Metabolic Age,Notes,5kHz Impedance\n"
       b"20261101000000,Tanita 9,80.5,20,35,33.7,-,412\n")
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 50
SEC = "valor-secreto-123"


def _subir(cl, datos=CSV, nombre="h.csv"):
    tok = csrf_de(cl.get("/cuerpo").text)
    return cl.post("/cuerpo/subir", data={"csrf": tok}, files={"archivo": (nombre, datos)})


def _admin_correos(ctx):
    return [e for e in ctx.enviados if "Datos nuevos" in e[1]]


def test_upsert_veces_aviso_y_sin_valores(web_ctx):
    uid, cl = nuevo(web_ctx)
    r = _subir(cl)
    assert r.status_code == 200 and "Tu hoja trae datos que todavía no conocemos y esos no se guardan. Ya le avisamos al equipo." in r.text
    assert 'value="80.5"' in r.text   # lo que el catálogo entiende, precargado
    _subir(cl)
    with web_ctx.sesiones() as db:
        filas = db.query(FormatoVisto).all()
        assert len(filas) == 1 and filas[0].veces == 2 and filas[0].tipo == "csv" and filas[0].usuario_id == uid
        assert filas[0].encabezados == ["metabolic age"] and filas[0].modelo_leido == "Tanita 9"
        todo = json.dumps([filas[0].encabezados, filas[0].modelo_leido])
        assert "80.5" not in todo and "33.7" not in todo


def test_un_correo_por_firma_al_dia(web_ctx):
    uid, cl = nuevo(web_ctx)
    _subir(cl)
    _subir(cl)
    _, cl2 = nuevo(web_ctx, "otra@x.com")
    _subir(cl2)   # misma firma, otra persona, mismo día: no manda otro
    mails = _admin_correos(web_ctx)
    assert len(mails) == 1 and mails[0][0] == "pedro@example.com"
    assert "c@x.com" in mails[0][2] and "csv" in mails[0][2] and "metabolic age" in mails[0][2]
    assert "80.5" not in mails[0][2] and "33.7" not in mails[0][2]


def test_el_correo_no_bloquea_la_subida(web_ctx):
    def truena(*a, **k):
        raise RuntimeError("red caída")
    _, cl = nuevo(web_ctx)
    web_ctx.app.state.enviar = truena
    assert _subir(cl).status_code == 200


def test_firma_de_etiqueta_y_nombres_y_sin_desconocidos_no_anota(web_ctx):
    uid, cl = nuevo(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        assert formatos.registrar(db, u, "foto", "Tanita BC-418", []) is None and db.query(FormatoVisto).count() == 0
        pend = formatos.registrar(db, u, "foto", "InBody 770 " + "x" * 200, ["Nuevo B", "Nuevo A"])
        assert pend and pend["encabezados"] == ["Nuevo A", "Nuevo B"]
        f = db.query(FormatoVisto).one()
        assert len(f.modelo_leido) <= 80 and f.tipo == "foto"
        assert formatos.registrar(db, u, "foto", "INBODY 770 " + "x" * 200, ["nuevo a", "nuevo b"]) is None   # misma firma hoy
        assert formatos.registrar(db, u, "foto", "InBody 770", ["Nuevo A"])   # otros datos: otra firma


def test_otra_marca_sin_datos_nuevos_no_anota_ni_avisa(web_ctx):
    _, cl = nuevo(web_ctx)
    r = _subir(cl, b"Date,Measurement device.,Weight(kg),Percent Body Fat(%),Skeletal Muscle Mass(kg)\n20261101000000,Tanita 9,80.5,20,35\n")
    assert r.status_code == 200 and "datos nuevos" not in r.text and not _admin_correos(web_ctx)
    with web_ctx.sesiones() as db:
        assert db.query(FormatoVisto).count() == 0


def test_foto_con_datos_nuevos_anota_solo_nombres(web_ctx, monkeypatch):
    from web import inbody_haiku as h
    uid, cl = nuevo(web_ctx)
    web_ctx.app.state.settings.anthropic_api_key = "k"
    leido = h._validar({"modelo": "InBody770", "peso_kg": 80.5, "pgc": 20, "mme_kg": 35, "desconocidos": ["Edad metabólica: 33"]})
    monkeypatch.setattr(h, "leer_imagen", lambda s, d, t, cliente=None: dict(leido))
    r = _subir(cl, PNG, "f.png")
    assert "todavía no conocemos" in r.text and len(_admin_correos(web_ctx)) == 1
    with web_ctx.sesiones() as db:
        f = db.query(FormatoVisto).one()
        assert (f.tipo, f.modelo_leido, f.encabezados) == ("foto", "InBody 770", ["Edad metabólica"])


def test_csv_sin_peso_no_gasta_lectura(web_ctx):
    from web import inbody_haiku as h
    uid, cl = nuevo(web_ctx)
    web_ctx.app.state.settings.anthropic_api_key = "k"
    assert _subir(cl, b"Date,Weight(kg),Percent Body Fat(%),Skeletal Muscle Mass(kg)\n20261101000000,-,20,35\n").status_code == 200
    with web_ctx.sesiones() as db:
        assert h.lecturas_del_mes(db, uid) == 0


def test_admin_lista_y_no_admin_no(web_ctx):
    _, cl = nuevo(web_ctx)
    _subir(cl)
    assert cl.get("/admin").status_code == 404
    _, adm = listo(web_ctx, "pedro@example.com")
    html = adm.get("/admin").text
    assert "Datos nuevos en básculas" in html and "c@x.com" in html and "metabolic age" in html


def test_descarga_incluye_y_borrado_elimina(web_ctx):
    uid, cl = nuevo(web_ctx)
    _subir(cl)
    z = zipfile.ZipFile(io.BytesIO(cl.get("/privacidad/mis-datos/descargar").content))
    datos = json.loads(z.read("formatos_vistos.json"))
    assert len(datos) == 1 and datos[0]["tipo"] == "csv" and "80.5" not in json.dumps(datos)
    tok = csrf_de(cl.get("/privacidad/mis-datos").text)
    assert cl.post("/privacidad/mis-datos/borrar", data={"csrf": tok, "confirmar": "BORRAR"}).status_code in (200, 303)
    with web_ctx.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(FormatoVisto)) == 0


def test_aviso_de_privacidad_lo_dice(web_ctx):
    assert "nunca tus valores" in web_ctx.cliente().get("/privacidad").text
