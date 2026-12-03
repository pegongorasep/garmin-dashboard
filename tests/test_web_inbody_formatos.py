"""G5: formatos de báscula no reconocidos (tabla, aviso, correo al admin, /admin, cuenta)."""
import io
import json
import zipfile

import sqlalchemy as sa

from ayudas import csrf_de, listo, nuevo
from web import formatos
from web.modelos import FormatoVisto, Usuario

CSV = (b"Date,Measurement device.,Weight(kg),Percent Body Fat(%),Skeletal Muscle Mass(kg)\n"
       b"20261101000000,Tanita 9,80.5,20,35\n")
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 50
SEC = "valor-secreto-123"


def _subir(cl, datos=CSV, nombre="h.csv"):
    tok = csrf_de(cl.get("/cuerpo").text)
    return cl.post("/cuerpo/subir", data={"csrf": tok}, files={"archivo": (nombre, datos)})


def _admin_correos(ctx):
    return [e for e in ctx.enviados if "sin reconocer" in e[1]]


def test_upsert_veces_aviso_y_sin_valores(web_ctx):
    uid, cl = nuevo(web_ctx)
    r = _subir(cl)
    assert r.status_code == 200 and "No reconocimos esta báscula; guardamos lo básico y ya le avisamos al equipo." in r.text
    assert 'value="80.5"' in r.text   # lo que el catálogo entiende, precargado
    _subir(cl)
    with web_ctx.sesiones() as db:
        filas = db.query(FormatoVisto).all()
        assert len(filas) == 1 and filas[0].veces == 2 and filas[0].tipo == "csv" and filas[0].usuario_id == uid
        assert "measurement device" in filas[0].encabezados and "weight" in filas[0].encabezados
        todo = json.dumps([filas[0].encabezados, filas[0].modelo_leido])
        assert "80.5" not in todo and "Tanita" not in todo


def test_un_correo_por_firma_al_dia(web_ctx):
    uid, cl = nuevo(web_ctx)
    _subir(cl)
    _subir(cl)
    _, cl2 = nuevo(web_ctx, "otra@x.com")
    _subir(cl2)   # misma firma, otra persona, mismo día: no manda otro
    mails = _admin_correos(web_ctx)
    assert len(mails) == 1 and mails[0][0] == "pedro@example.com"
    assert "c@x.com" in mails[0][2] and "csv" in mails[0][2] and "measurement device" in mails[0][2]
    assert "80.5" not in mails[0][2]


def test_el_correo_no_bloquea_la_subida(web_ctx):
    def truena(*a, **k):
        raise RuntimeError("red caída")
    _, cl = nuevo(web_ctx)
    web_ctx.app.state.enviar = truena
    assert _subir(cl).status_code == 200


def test_foto_guarda_modelo_sin_valores(web_ctx):
    uid, cl = nuevo(web_ctx)
    with web_ctx.sesiones() as db:
        pend = formatos.registrar(db, db.get(Usuario, uid), "foto", "Tanita BC-418  " + "x" * 200, None)
        assert pend and pend["modelo"].startswith("Tanita BC-418")
        f = db.query(FormatoVisto).one()
        assert len(f.modelo_leido) <= 80 and f.encabezados is None and f.tipo == "foto"
        assert formatos.registrar(db, db.get(Usuario, uid), "foto", "TANITA bc-418  " + "x" * 200, None) is None   # misma firma hoy


def test_haiku_devuelve_modelo_leido():
    import httpx
    from web import inbody_haiku as h
    from web.config import Settings

    def f(req):
        t = "no_reconocida: Tanita BC-418" if json.loads(req.content)["max_tokens"] == 100 else '{"peso_kg": 70}'
        return httpx.Response(200, json={"content": [{"type": "text", "text": t}]})
    out = h.leer_imagen(Settings(anthropic_api_key="k"), b"x", "png", httpx.Client(transport=httpx.MockTransport(f)))
    assert out["bascula"] == "no_reconocida" and out["modelo_leido"] == "Tanita BC-418"


def test_admin_lista_y_no_admin_no(web_ctx):
    _, cl = nuevo(web_ctx)
    _subir(cl)
    assert cl.get("/admin").status_code == 404
    _, adm = listo(web_ctx, "pedro@example.com")
    html = adm.get("/admin").text
    assert "Formatos no reconocidos" in html and "c@x.com" in html and "measurement device" in html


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
