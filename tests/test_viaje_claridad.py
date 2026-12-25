"""Clarity in groups (docs/PLAN_NIVELES_RUTAS.md, T4): removing asks first and both the removed and the one who leaves are told; the
non-admin of a group with no route is not asked where the group goes; the picker opens in the version of whoever looks."""
from datetime import date, timedelta
from pathlib import Path

import sqlalchemy as sa

from dashboard import i18n
from web import grupos, viaje_grupo, viajes_orden
from web.modelos import Grupo, ViajeTramo
from test_web_viaje_grupo import Mundo, viajes_redondos  # noqa: F401

D = date
RAIZ = Path(__file__).resolve().parent.parent


def test_quitar_pide_confirmacion(web_ctx):
    m = Mundo(web_ctx)
    html = m.cl["Ana"].get(f"/grupos/{m.gid}").text
    assert f'action="/grupos/{m.gid}/quitar/{m.ids["Beto"]}" data-confirmar="¿Quitar a Beto P de Los Fieras?' in html


def test_a_quien_quitan_se_le_dice_y_a_quien_sale_tambien(web_ctx):
    m = Mundo(web_ctx)
    m.post("Ana", f"/grupos/{m.gid}/quitar/{m.ids['Beto']}")
    m.post("Carla", f"/grupos/{m.gid}/salir")
    with m.ctx.sesiones() as db:
        assert grupos.salidas_de(db, m.ids["Beto"], "es") == ["Ya no estás en Los Fieras: quien administra el grupo te quitó. Lo que hiciste se queda en su viaje."]
        assert grupos.salidas_de(db, m.ids["Carla"], "es") == ["Saliste de Los Fieras."]
        assert grupos.salidas_de(db, m.ids["Ana"], "es") == []   # still in
    assert "Ya no estás en Los Fieras" in m.cl["Beto"].get("/grupos").text and "Saliste de Los Fieras" in m.cl["Carla"].get("/grupos").text
    assert "Saliste de" not in m.cl["Ana"].get("/grupos").text


def test_el_aviso_de_salida_caduca_y_se_borra_con_la_cuenta(web_ctx):
    m = Mundo(web_ctx)
    m.post("Carla", f"/grupos/{m.gid}/salir")
    with m.ctx.sesiones() as db:
        db.execute(sa.text("update salidas_grupo set creado = :c"), {"c": grupos.ahora() - timedelta(days=grupos.DIAS_SALIDA + 1)})
        db.commit()
        assert grupos.salidas_de(db, m.ids["Carla"], "es") == []


def test_quien_no_administra_no_oye_a_donde_va_el_grupo(web_ctx):
    pre = lambda **k: viajes_orden.titular("sin_ruta", None, "es", "km", False, True, **k)["pre"]   # noqa: E731
    assert pre() == "¿A dónde va el grupo?"
    assert pre(admin_nombre="Paty") == "Paty todavía no elige ruta"
    assert viajes_orden.titular("sin_ruta", None, "en", "km", False, True, "Paty")["pre"] == "Paty has not picked a route yet"


def test_el_selector_abre_en_la_version_de_quien_mira(web_ctx):
    m = Mundo(web_ctx)
    with m.ctx.sesiones() as db:
        db.execute(sa.update(Grupo).where(Grupo.id == m.gid).values(creado_por=m.ids["Ana"]))
        db.commit()
    for dia in (17, 18, 19):
        m.corre("Ana", dia, 5.0)
        m.corre("Beto", dia, 3.0, tipo="walking")
    assert m.ver("Ana").json()["version"] == "correr" and m.ver("Beto").json()["version"] == "caminar"


def test_cuenta_desde_que_entraste_solo_para_quien_entro_despues(web_ctx):
    m = Mundo(web_ctx, nombres=("Ana", "Beto"))
    m.elegir("cancun")
    with m.ctx.sesiones() as db:
        m.nuevo(db, "Carla")
        viaje_grupo.entra(db, m.gid, m.ids["Carla"], D(2026, 11, 20))
        db.execute(sa.update(ViajeTramo).where(ViajeTramo.usuario_id == m.ids["Carla"]).values(creado=grupos.ahora() + timedelta(days=1)))
        db.commit()
    m.corre("Ana", 20, 4.0)
    m.corre("Carla", 20, 2.0)
    with m.ctx.sesiones() as db:
        ana = viaje_grupo._tarjeta_hoy(db, m.gid, m.ids["Ana"], D(2026, 11, 20), "es")
        carla = viaje_grupo._tarjeta_hoy(db, m.gid, m.ids["Carla"], D(2026, 11, 20), "es")
    assert "mi_tarde" not in ana and carla["mi_tarde"] is True
    assert "mi_desde" not in ana and carla["mi_desde"] == "2026-11-20"   # the day their km start counting (Hoy card line)


def test_los_textos_dicen_caminar_y_quienes_ya_no_estan():
    es = (RAIZ / "i18n" / "es.yaml").read_text()
    assert 'sitio.viaje.esc_ya_x: "Todo lo que corras o camines' in es
    assert 'sitio.viaje.g_otros: "Quienes salieron o están en pausa"' in es
    assert i18n.t("grupos.salida_salio", "en", grupo="X") == "You left X."


def test_la_ultima_persona_que_sale_borra_el_grupo_y_se_le_dice(web_ctx):
    """Sim6 B4: the only member leaving deletes the group row, and the confirmation says so."""
    m = Mundo(web_ctx)
    for quien in ("Beto", "Carla"):
        m.post(quien, f"/grupos/{m.gid}/salir")
    m.post("Ana", f"/grupos/{m.gid}/salir")
    with m.ctx.sesiones() as db:
        assert db.get(Grupo, m.gid) is None
        assert grupos.salidas_de(db, m.ids["Ana"], "es") == ["Saliste de Los Fieras. El grupo se quedó sin nadie y se borró."]
        assert grupos.salidas_de(db, m.ids["Ana"], "en") == ["You left Los Fieras. The group was left with nobody and was deleted."]
        assert grupos.salidas_de(db, m.ids["Carla"], "es") == ["Saliste de Los Fieras."]


def test_borrar_la_cuenta_deja_una_linea_neutra_en_cada_grupo(web_ctx):
    """Sim6 B4 (item 14): a deleted account leaves «Alguien salió del grupo» (no name: the account is gone) in the chat of each group that remains."""
    from web import chat, cuenta
    from web.modelos import ChatMensaje, Usuario
    m = Mundo(web_ctx)
    with m.ctx.sesiones() as db:
        cuenta.borrar_cuenta(db, db.get(Usuario, m.ids["Carla"]))
        lineas = [x for x in db.scalars(sa.select(ChatMensaje).where(ChatMensaje.grupo_id == m.gid, ChatMensaje.tipo == "auto"))]
        assert [(x.autor_id, x.dato["tipo"]) for x in lineas] == [(None, "salio_cuenta")]
        assert chat.texto_auto(lineas[0].dato, "es") == "Alguien salió del grupo"
        assert chat.texto_auto(lineas[0].dato, "en") == "Someone left the group"
    textos = [x["texto"] for x in m.cl["Ana"].get(f"/api/grupos/{m.gid}/chat").json()["mensajes"]]
    assert "Alguien salió del grupo" in textos


def test_sim6_b7_the_admins_name_keeps_its_capital_after_the_greeting():
    """After «Teresa, » the headline goes in lower case, but not when it starts with the admin's NAME («Yolanda todavía no elige ruta»)."""
    for idioma, texto in (("es", "Yolanda Canul todavía no elige ruta"), ("en", "Yolanda Canul has not picked a route yet")):
        t = viajes_orden.titular("sin_ruta", None, idioma, "km", False, False, "Yolanda Canul")
        assert t["pre"] == texto and t["pre_n"] == texto
    assert viajes_orden.titular("sin_ruta", None, "es", "km", False, False)["pre_n"] == "el grupo aún no tiene ruta"
