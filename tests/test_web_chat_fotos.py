"""Fotos en el chat (docs/PLAN_FOTOS_CHAT.md, F1): recodificación sin metadatos, membresía, borrado, tope diario y CSRF."""
import io
from pathlib import Path

from PIL import Image

from ayudas import csrf_de, tres, uid_de, post_grupos as post
from web import cuenta, fotos_chat
from web.modelos import ChatMensaje, Usuario


def _jpeg_con_gps(ancho=3000, alto=2000) -> bytes:
    im = Image.new("RGB", (ancho, alto), (200, 30, 30))
    ex = Image.Exif()
    ex[0x010F] = "CamaraFalsa"
    ex[0x8825] = {1: "N", 2: (19.0, 25.0, 0.0), 3: "W", 4: (99.0, 8.0, 0.0)}   # GPS
    b = io.BytesIO()
    im.save(b, "JPEG", exif=ex)
    return b.getvalue()


def _png_alfa() -> bytes:
    b = io.BytesIO()
    Image.new("RGBA", (40, 20), (0, 0, 255, 0)).save(b, "PNG")
    return b.getvalue()


def enviar(cl, gid, datos=None, texto="", nombre="f.jpg", csrf=True):
    data = {"texto": texto}
    if csrf:
        data["csrf"] = csrf_de(cl.get("/grupos/nuevo").text)
    files = {"foto": (nombre, datos)} if datos is not None else None
    return cl.post(f"/api/grupos/{gid}/chat", data=data, files=files)


def _listo(web_ctx, tmp_path):
    web_ctx.settings.fotos_dir = str(tmp_path)
    return tres(web_ctx)


def test_foto_sin_exif_y_achicada(web_ctx, tmp_path):
    a, b, c, gid = _listo(web_ctx, tmp_path)
    r = enviar(a, gid, _jpeg_con_gps(), "mira")
    assert r.status_code == 200, r.text
    j = r.json()
    assert j["texto"] == "mira" and j["foto"]["url"] == f"/api/grupos/{gid}/chat/foto/{j['id']}"
    assert max(j["foto"]["ancho"], j["foto"]["alto"]) == 1600 and j["foto"]["ancho"] == 1600
    g = b.get(j["foto"]["url"])
    assert g.status_code == 200 and g.headers["content-type"] == "image/jpeg"
    assert "immutable" in g.headers["cache-control"] and g.headers["cache-control"].startswith("private")
    im = Image.open(io.BytesIO(g.content))
    assert im.size == (1600, 1067) and not im.getexif() and "exif" not in im.info
    archivos = list(Path(tmp_path).rglob("*.jpg"))
    assert len(archivos) == 1
    crudo = archivos[0].read_bytes()
    assert b"CamaraFalsa" not in crudo and b"Exif" not in crudo
    assert not Image.open(io.BytesIO(crudo)).getexif()
    # los demás lo ven en el listado
    assert b.get(f"/api/grupos/{gid}/chat").json()["mensajes"][0]["foto"]["alto"] == 1067


def test_foto_sola_png_alfa_y_texto_vacio(web_ctx, tmp_path):
    a, b, c, gid = _listo(web_ctx, tmp_path)
    r = enviar(a, gid, _png_alfa(), "", "f.png")
    assert r.status_code == 200 and r.json()["texto"] is None and r.json()["foto"]["ancho"] == 40
    im = Image.open(io.BytesIO(a.get(r.json()["foto"]["url"]).content))
    assert im.mode == "RGB" and im.getpixel((5, 5)) == (255, 255, 255) or sum(im.getpixel((5, 5))) > 740
    assert enviar(a, gid, None, "").status_code == 400   # ni texto ni foto


def test_no_imagen_y_grande_rechazadas(web_ctx, tmp_path):
    a, b, c, gid = _listo(web_ctx, tmp_path)
    r = enviar(a, gid, b"esto no es una imagen", "x", "f.jpg")
    assert r.status_code == 400 and "imagen" in r.json()["error"]
    assert enviar(a, gid, b"0" * (fotos_chat.MAX_BYTES + 5), "x").status_code == 400
    assert not list(Path(tmp_path).rglob("*.jpg"))
    assert b.get(f"/api/grupos/{gid}/chat").json()["mensajes"] == []


def test_no_miembro_404_y_sin_sesion(web_ctx, tmp_path):
    a, b, c, gid = _listo(web_ctx, tmp_path)
    j = enviar(a, gid, _png_alfa()).json()
    assert c.get(j["foto"]["url"]).status_code == 404
    assert enviar(c, gid, _png_alfa()).status_code == 404
    assert web_ctx.cliente().get(j["foto"]["url"]).status_code == 401
    assert b.get(f"/api/grupos/{gid}/chat/foto/99999").status_code == 404


def test_borrar_mensaje_borra_el_objeto(web_ctx, tmp_path):
    a, b, c, gid = _listo(web_ctx, tmp_path)
    j = enviar(b, gid, _png_alfa(), "hola").json()
    assert len(list(Path(tmp_path).rglob("*.jpg"))) == 1
    assert post(b, f"/api/grupos/{gid}/chat/{j['id']}/borrar").status_code == 200
    assert not list(Path(tmp_path).rglob("*.jpg"))
    assert a.get(j["foto"]["url"]).status_code == 404
    with web_ctx.sesiones() as db:
        assert db.get(ChatMensaje, j["id"]).foto_clave is None


def test_borrar_cuenta_y_grupo_borran_fotos(web_ctx, tmp_path):
    a, b, c, gid = _listo(web_ctx, tmp_path)
    enviar(b, gid, _png_alfa())
    enviar(a, gid, _png_alfa())
    assert len(list(Path(tmp_path).rglob("*.jpg"))) == 2
    post(b, f"/grupos/{gid}/salir")   # salir: sus mensajes y fotos se quedan
    assert len(list(Path(tmp_path).rglob("*.jpg"))) == 2
    ub = uid_de(web_ctx, "b@x.com")
    with web_ctx.sesiones() as db:
        cuenta.borrar_cuenta(db, db.get(Usuario, ub))
    assert len(list(Path(tmp_path).rglob("*.jpg"))) == 1
    post(a, f"/grupos/{gid}/salir")   # era la única: el grupo se borra con sus fotos
    assert not list(Path(tmp_path).rglob("*.jpg"))


def test_tope_30_fotos_al_dia(web_ctx, tmp_path, monkeypatch):
    from web import chat
    a, b, c, gid = _listo(web_ctx, tmp_path)
    monkeypatch.setattr(chat, "MAX_POR_MINUTO", 1000)
    foto = _png_alfa()
    for _ in range(30):
        assert enviar(a, gid, foto).status_code == 200
    r = enviar(a, gid, foto)
    assert r.status_code == 429 and "30" in r.json()["error"]
    assert enviar(a, gid, None, "solo texto").status_code == 200   # el texto sigue
    assert enviar(b, gid, foto).status_code == 200                  # el tope es por persona


def test_csrf_obligatorio(web_ctx, tmp_path):
    a, b, c, gid = _listo(web_ctx, tmp_path)
    assert enviar(a, gid, _png_alfa(), csrf=False).status_code == 403
    assert not list(Path(tmp_path).rglob("*.jpg"))


def test_chat_chiquito_dice_foto(web_ctx, tmp_path):
    from web import chat
    a, b, c, gid = _listo(web_ctx, tmp_path)
    enviar(a, gid, _png_alfa(), "mira")
    enviar(a, gid, _png_alfa())
    class R:
        class state:
            idioma = "es"
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid_de(web_ctx, "b@x.com"))
        t = chat.ultimos(db, R, u, [gid])[gid]
    assert [x.get("texto") or "" for x in t] == ["mira", ""]
    assert all(x["foto"]["url"] == f"/api/grupos/{gid}/chat/foto/{x['id']}" and x["foto"]["ancho"] > 0 for x in t)
