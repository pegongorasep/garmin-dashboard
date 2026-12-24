"""La barra de arriba (_nav.html): «← Inicio», las secciones de Ajustes con la actual resaltada y la versión del coach."""
import re

import pytest

from web.modelos import Coach, Usuario
from ayudas import crear_usuario, entrar, listo

SECCIONES = ["/ajustes", "/ajustes/zonas", "/plan/acciones", "/cuerpo", "/historial", "/coach", "/conexiones", "/notificaciones", "/cuenta/formas", "/privacidad/mis-datos"]


def barra(html):
    nav = re.search(r'<nav class="nav-pag".*?</nav>', html, re.S).group(0)
    return re.findall(r'<li><a href="([^"]+)"', nav), re.findall(r'<li><a href="([^"]+)" aria-current="page"', nav), nav


@pytest.mark.parametrize("pagina, actual", [
    ("/ajustes", "/ajustes"), ("/perfil", "/ajustes"), ("/plan/acciones", "/plan/acciones"), ("/cuerpo", "/cuerpo"), ("/cuerpo/nuevo", "/cuerpo"),
    ("/historial", "/historial"), ("/coach", "/coach"), ("/conexiones", "/conexiones"), ("/ayuda/conector", "/conexiones"),
    ("/notificaciones", "/notificaciones"), ("/cuenta/formas", "/cuenta/formas"), ("/privacidad/mis-datos", "/privacidad/mis-datos")])
def test_cada_seccion_se_resalta(web_ctx, pagina, actual):
    _, cl = listo(web_ctx)
    r = cl.get(pagina)
    assert r.status_code == 200
    ligas, activa, nav = barra(r.text)
    # one list in «Ajustes» (hub), not ten pills above every page: each section only has the way back
    assert ligas == [] and 'href="/ajustes/inicio">← Ajustes' in nav


@pytest.mark.parametrize("pagina", ["/aprende", "/grupos", "/actividad/nueva"])
def test_fuera_de_ajustes_solo_inicio(web_ctx, pagina):
    _, cl = listo(web_ctx)
    ligas, _, nav = barra(cl.get(pagina).text)
    assert ligas == [] and 'href="/">← Inicio' in nav


def test_ajustes_junta_preferencias_y_el_idioma_solo_va_en_el_pie(web_ctx):
    _, cl = listo(web_ctx)
    html = cl.get("/ajustes").text
    assert ">Preferencias</h2>" in html and ">Perfil</h2>" not in html and ">Cuerpo</h2>" not in html
    assert html.count('action="/idioma"') == 1 and 'class="pie-idioma"' in html


def test_el_coach_ve_solo_las_secciones_de_su_atleta(web_ctx):
    uid, _ = listo(web_ctx)
    coach = crear_usuario(web_ctx, "coach@x.com")
    with web_ctx.sesiones() as db:
        db.add(Coach(atleta_id=uid, coach_id=coach))
        db.get(Usuario, coach).es_admin = True
        db.commit()
    cl = entrar(web_ctx, web_ctx.cliente(), "coach@x.com")
    ligas, activa, _ = barra(cl.get(f"/a/{uid}/historial").text)
    assert ligas == [f"/a/{uid}/{s}" for s in ("ajustes", "ajustes/zonas", "plan/acciones", "cuerpo", "historial")] and activa == [f"/a/{uid}/historial"]


def test_paginas_sin_sesion_tienen_el_cambio_de_idioma_arriba(web_ctx):
    cl = web_ctx.cliente()
    html = cl.get("/entrar").text
    arriba = html.split("<main")[0]
    assert 'class="idioma-arriba"' in arriba and 'name="idioma" value="en"' in arriba   # in Spanish the button offers English
    cl.headers["accept-language"] = "en-GB,en;q=0.8"
    html = cl.get("/entrar").text   # no cookie: the browser's language decides, and the button offers the other one
    assert '<html lang="en"' in html and 'name="idioma" value="es"' in html.split("<main")[0]


def test_el_hub_de_ajustes_agrupa_y_a_quien_solo_camina_le_esconde_lo_de_entrenar(web_ctx):
    from web import ajustes_hub
    _, cl = listo(web_ctx)
    html = cl.get("/ajustes/inicio").text
    assert [t for t in ("Tú", "Avisos", "Entrenamiento", "Avanzado") if f">{t}</h2>" in html]
    assert 'href="/ajustes/zonas"' in html and 'href="/perfil"' in html
    camina = ajustes_hub.grupos_de(entreno=False, con_plan=False)
    urls = [f["url"] for g in camina for f in g["filas"]]
    assert [g["id"] for g in camina] == ["tu", "avisos", "avanzado"]
    assert not {"/ajustes/zonas", "/plan/nuevo", "/plan/acciones", "/coach", "/cuerpo", "/conexiones"} & set(urls)
    corre = {f["id"]: f["url"] for g in ajustes_hub.grupos_de(entreno=True, con_plan=False) for f in g["filas"]}
    assert corre["plan"] == "/plan/nuevo" and corre["zonas"] == "/ajustes/zonas" and corre["ia"] == "/conexiones"
    assert {f["id"]: f["url"] for g in ajustes_hub.grupos_de(entreno=True, con_plan=True) for f in g["filas"]}["plan"] == "/plan/acciones"
    assert web_ctx.cliente().get("/ajustes/inicio").status_code == 303
