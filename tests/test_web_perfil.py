"""G1: nombre, apellido y foto de perfil."""
import io
import zipfile

from PIL import Image

from web import perfil
from web.modelos import Coach, FotoPerfil, Usuario
from ayudas import con_exif_gps, crear_usuario, csrf_de, entrar


def usuario_sin_nombre(ctx, correo="n@x.com"):
    uid = crear_usuario(ctx, correo)
    with ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        u.nombre = u.apellido = None
        db.commit()
    return uid, entrar(ctx, ctx.cliente(), correo)


def enviar(cl, nombre="Luis", apellido="Pérez", foto=None, acepto="on", **extra):
    tk = csrf_de(cl.get("/perfil").text)
    archivos = {"foto": ("f.jpg", foto, "image/jpeg")} if foto is not None else None
    return cl.post("/perfil", data={"csrf": tk, "nombre": nombre, "apellido": apellido, **({"acepto": acepto} if acepto else {}), **extra}, files=archivos)


def test_cuenta_existente_va_a_perfil_una_sola_vez(web_ctx):
    uid, cl = usuario_sin_nombre(web_ctx)
    assert cl.get("/").headers["location"] == "/perfil"
    assert cl.get("/bienvenida").headers["location"] == "/perfil"
    r = enviar(cl)
    assert r.status_code == 303 and r.headers["location"] == "/instalar?siguiente=/"
    assert cl.get("/").headers.get("location") != "/perfil"
    assert cl.get("/bienvenida").headers.get("location") != "/perfil"
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        assert (u.nombre, u.apellido) == ("Luis", "Pérez")


def test_nombre_y_apellido_son_obligatorios(web_ctx):
    uid, cl = usuario_sin_nombre(web_ctx)
    assert enviar(cl, apellido="  ").status_code == 400
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, uid).nombre is None


def test_la_foto_se_recodifica_sin_exif(web_ctx):
    uid, cl = usuario_sin_nombre(web_ctx)
    original = con_exif_gps()
    assert b"CamaraSecreta" in original and b"Exif" in original
    assert enviar(cl, foto=original).status_code == 303
    with web_ctx.sesiones() as db:
        datos = db.get(FotoPerfil, uid).contenido
    assert b"CamaraSecreta" not in datos and b"Exif" not in datos and b"EXIF" not in datos
    im = Image.open(io.BytesIO(datos))
    assert im.size == (256, 256) and im.format == "WEBP" and not im.getexif()
    r = cl.get(f"/perfil/foto/{uid}")
    assert r.status_code == 200 and r.headers["content-type"] == "image/webp" and r.content == datos


def test_mas_de_5_mb_se_rechaza(web_ctx):
    uid, cl = usuario_sin_nombre(web_ctx)
    r = enviar(cl, foto=b"\xff\xd8" + b"0" * (perfil.MAX_BYTES + 10))
    assert r.status_code == 400 and "5 MB" in r.text
    with web_ctx.sesiones() as db:
        assert db.get(FotoPerfil, uid) is None and db.get(Usuario, uid).nombre is None


def test_un_archivo_que_no_es_imagen_se_rechaza(web_ctx):
    uid, cl = usuario_sin_nombre(web_ctx)
    assert enviar(cl, foto=b"<?php echo 1; ?>").status_code == 400
    assert enviar(cl, foto=con_exif_gps(formato="GIF") if False else b"GIF89a" + b"0" * 50).status_code == 400
    buf = io.BytesIO(); Image.new("RGB", (8, 8)).save(buf, "BMP")
    assert enviar(cl, foto=buf.getvalue()).status_code == 400   # imagen válida pero de formato no permitido
    with web_ctx.sesiones() as db:
        assert db.get(FotoPerfil, uid) is None


def test_quien_no_es_de_la_persona_recibe_404_en_la_foto(web_ctx):
    uid, cl = usuario_sin_nombre(web_ctx)
    enviar(cl, foto=con_exif_gps())
    otro = crear_usuario(web_ctx, "o@x.com")
    cl_otro = entrar(web_ctx, web_ctx.cliente(), "o@x.com")
    assert cl_otro.get(f"/perfil/foto/{uid}").status_code == 404
    assert web_ctx.cliente().get(f"/perfil/foto/{uid}").status_code == 404   # sin sesión
    with web_ctx.sesiones() as db:
        db.add(Coach(atleta_id=uid, coach_id=otro))
        db.commit()
    assert cl_otro.get(f"/perfil/foto/{uid}").status_code == 200   # su coach sí
    assert cl_otro.get(f"/perfil/foto/{otro}").status_code == 404   # sin foto


def test_quitar_foto_y_cobertura_de_zip_y_borrado(web_ctx):
    uid, cl = usuario_sin_nombre(web_ctx)
    enviar(cl, foto=con_exif_gps())
    z = zipfile.ZipFile(io.BytesIO(cl.get("/privacidad/mis-datos/descargar").content))
    assert "foto_perfil.webp" in z.namelist() and '"Luis"' in z.read("cuenta.json").decode()
    enviar(cl, quitar_foto="on")
    assert cl.get(f"/perfil/foto/{uid}").status_code == 404
    enviar(cl, foto=con_exif_gps())
    from web import cuenta
    with web_ctx.sesiones() as db:
        cuenta.borrar_cuenta(db, db.get(Usuario, uid))
        assert db.get(FotoPerfil, uid) is None


def test_iniciales_y_color_estable():
    u = Usuario(id=7, correo="x@x.com", nombre="ana", apellido="López")
    assert perfil.iniciales(u) == "AL"
    assert perfil.iniciales(Usuario(id=1, correo="zeta@x.com")) == "Z"
    assert perfil.color_de(7) == perfil.color_de(7) == 1 and perfil.color_de(13) == 1
    assert {perfil.color_de(i) for i in range(1, 20)} == set(range(perfil.COLORES))


def test_el_avatar_sin_foto_muestra_iniciales_y_clase_de_color(web_ctx):
    uid, cl = usuario_sin_nombre(web_ctx)
    enviar(cl, nombre="Marta", apellido="Ruiz")
    html = cl.get("/perfil").text
    assert f'avatar av-{uid % 6} g' in html and ">MR<" in html
    enviar(cl, foto=con_exif_gps())
    assert f'src="/perfil/foto/{uid}"' in cl.get("/perfil").text


def test_invitacion_perfil_inicio_sin_pasar_por_bienvenida(web_ctx):
    from web.modelos import Consentimiento
    from web.privacidad import VERSION_AVISO
    uid, cl = usuario_sin_nombre(web_ctx, "i@x.com")
    assert cl.get("/").headers["location"] == "/perfil"
    r = cl.get("/perfil")
    assert "acepto expresamente" in r.text and 'name="acepto"' in r.text
    assert enviar(cl, acepto=None).status_code == 400   # sin la casilla no avanza
    with web_ctx.sesiones() as db:
        assert db.query(Consentimiento).count() == 0 and db.get(Usuario, uid).nombre is None
    r = enviar(cl)
    assert r.status_code == 303 and r.headers["location"] == "/instalar?siguiente=/"
    with web_ctx.sesiones() as db:
        assert db.query(Consentimiento).one().version_aviso == VERSION_AVISO
    assert cl.get("/").status_code == 200
    assert 'name="acepto"' not in cl.get("/perfil").text   # ya completo: sin casilla


def test_aviso_nuevo_se_acepta_en_un_dialogo_sobre_hoy(web_ctx, monkeypatch):
    from web import onboarding, perfil as perfil_mod
    from web.modelos import Consentimiento
    uid, cl = usuario_sin_nombre(web_ctx, "v@x.com")
    assert enviar(cl, nombre="Luis", apellido="Pérez").status_code == 303
    assert 'id="aviso-nuevo"' not in cl.get("/").text
    monkeypatch.setattr(onboarding, "VERSION_AVISO", "2099-01.1")
    monkeypatch.setattr(perfil_mod, "VERSION_AVISO", "2099-01.1")
    r = cl.get("/")
    assert r.status_code == 200 and 'id="aviso-nuevo"' in r.text and "/estaticos/aviso_nuevo.js?v=" in r.text
    assert cl.get("/perfil").headers["location"] == "/"
    tk = csrf_de(r.text)
    assert cl.post("/privacidad/aceptar", data={"acepto": "on"}).status_code == 403   # sin CSRF
    assert cl.post("/privacidad/aceptar", data={"csrf": tk}).headers["location"] == "/"   # sin la casilla
    assert 'id="aviso-nuevo"' in cl.get("/").text
    assert cl.post("/privacidad/aceptar", data={"csrf": tk, "acepto": "on"}).headers["location"] == "/"
    cl.post("/privacidad/aceptar", data={"csrf": tk, "acepto": "on"})   # doble envío: un solo consentimiento
    with web_ctx.sesiones() as db:
        assert sorted(c.version_aviso for c in db.query(Consentimiento)) == ["2026-12.3", "2099-01.1"]
    assert 'id="aviso-nuevo"' not in cl.get("/").text
    assert cl.get("/perfil").status_code == 200


def test_perfil_trae_la_ventana_de_recorte_y_funciona_sin_js(web_ctx):
    uid, cl = usuario_sin_nombre(web_ctx)
    html = cl.get("/perfil").text
    assert 'id="recorte"' in html and "/estaticos/foto.js?v=" in html
    assert html.count('name="foto"') == 1 and 'name="quitar_foto"' not in html   # sin foto no hay qué quitar
    assert "Subir foto" in html and "«Continuar»" in html
    assert cl.get("/estaticos/foto.js").status_code == 200
    enviar(cl, foto=con_exif_gps())
    html = cl.get("/perfil").text
    assert "Cambiar foto" in html and 'name="quitar_foto"' in html and "«Guardar»" in html


def test_la_foto_guardada_es_ligera(web_ctx):
    uid, cl = usuario_sin_nombre(web_ctx)
    buf = io.BytesIO()
    Image.effect_noise((1600, 1200), 40).convert("RGB").save(buf, "JPEG", quality=95)   # el peor caso: puro detalle
    assert enviar(cl, foto=buf.getvalue()).status_code == 303
    with web_ctx.sesiones() as db:
        assert len(db.get(FotoPerfil, uid).contenido) < 40_000


def test_el_detalle_de_privacidad_empieza_diciendo_que_sin_reloj_no_se_guarda_eso(web_ctx):
    """Day 9: someone without a watch read «HRV», «datos sensibles» and «una IA» and almost left. The legal text stays; one plain sentence goes first."""
    uid, cl = usuario_sin_nombre(web_ctx)
    html = cl.get("/perfil").text
    frase = "no guardamos HRV, sueño ni composición corporal medidos por ellos"
    assert frase in html
    assert html.index(frase) < html.index("Guardamos tus actividades y lo que anotes")


def test_formularios_con_mensajes_de_validacion_en_el_idioma_de_la_pagina(web_ctx):
    """The browser's own bubbles follow the browser language: a script gives the required fields messages in the page language."""
    uid, cl = usuario_sin_nombre(web_ctx)
    t = cl.get("/perfil").text
    assert "/estaticos/validacion.js" in t and 'data-vacio="Llena este campo."' in t and 'data-casilla="Marca esta casilla' in t
    assert cl.get("/estaticos/validacion.js").status_code == 200
    assert "Obligatorio" in t.split('name="apellido"')[1].split("</label>")[0]   # the surname says it is required
    assert "/estaticos/validacion.js" in web_ctx.cliente().get("/entrar").text


def test_profile_photo_with_too_many_pixels_is_refused_before_decoding():
    """A tiny file can declare a huge canvas: Pillow only warns between 1x and 2x MAX_IMAGE_PIXELS, so we check ourselves."""
    import io

    import pytest
    from PIL import Image

    from web import perfil
    grande = io.BytesIO()
    Image.new("1", (6000, 5000)).save(grande, "PNG")   # 30 M pixels, a few KB
    assert len(grande.getvalue()) < perfil.MAX_BYTES
    with pytest.raises(perfil.FotoInvalida) as error:
        perfil.procesar_foto(grande.getvalue())
    assert error.value.args[0] == "perfil.err_grande"
