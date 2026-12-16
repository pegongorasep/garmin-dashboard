"""U2: /admin/uso (web/uso.resumen + plantilla). Solo admin, cifras sembradas, sin correos, pocas consultas."""
import re
from datetime import date, datetime, timedelta

import sqlalchemy as sa

from ayudas import HOY, listo
from web import uso
from web.modelos import (ActividadManual, Logro, NotificacionEnviada, Plan, Subida, SuscripcionPush, UsoDiario, Usuario)

DIA = HOY.date()   # 2026-11-25


def _uso(db, uid, dia, evento, veces=1):
    db.add(UsoDiario(usuario_id=uid, dia=dia, evento=evento, veces=veces))


def _sembrar(web_ctx):
    a, cl = listo(web_ctx, "pedro@example.com")   # admin
    b, _ = listo(web_ctx, "bea-secreta@x.com")
    c, _ = listo(web_ctx, "carlos-secreto@x.com")
    d, _ = listo(web_ctx, "dormida@x.com")
    with web_ctx.sesiones() as db:
        _uso(db, a, DIA, "abrir", 3)
        _uso(db, a, DIA, "app")
        _uso(db, a, DIA, "p:hoy", 2)
        _uso(db, b, DIA, "abrir", 2)
        _uso(db, b, DIA - timedelta(days=2), "abrir", 4)
        _uso(db, b, DIA, "p:plan", 1)
        _uso(db, b, DIA, "push:chat", 2)
        _uso(db, c, DIA - timedelta(days=20), "abrir", 1)
        _uso(db, c, DIA - timedelta(days=20), "p:hoy", 1)
        db.add(NotificacionEnviada(usuario_id=b, clave="chat:1:9"))
        db.add(NotificacionEnviada(usuario_id=b, clave="grupoact:1:x"))
        db.add(NotificacionEnviada(usuario_id=c, clave="coach:3"))
        db.add(SuscripcionPush(usuario_id=b, sesion_id="s", endpoint="https://fcm.googleapis.com/x", p256dh="p", auth="a"))
        db.add(Logro(usuario_id=b, tipo="semana", clave="2026-11-16", fecha=DIA - timedelta(days=5)))
        db.add(ActividadManual(usuario_id=b, fecha=DIA - timedelta(days=1), tipo="correr", duracion_s=1800, distancia_m=5000))
        db.add(Subida(usuario_id=c, motor="x", fecha=datetime(2026, 11, 20)))
        u = db.get(Usuario, c)
        u.repo, u.gh_instalacion = "c/garmin", 5
        db.commit()
    return a, b, c, d, cl


def test_no_admin_404(web_ctx):
    _, cl = listo(web_ctx, "a@x.com")
    assert cl.get("/admin/uso").status_code == 404
    assert web_ctx.cliente().get("/admin/uso").status_code == 404


def test_cifras_pantallas_y_por_persona(web_ctx):
    a, b, c, d, cl = _sembrar(web_ctx)
    assert "/admin/uso" in cl.get("/admin").text
    r = cl.get("/admin/uso")
    assert r.status_code == 200
    with web_ctx.sesiones() as db:
        res = uso.resumen(db, DIA, 30, a)
    assert res["cifras"] == {"hoy": 2, "d7": 2, "d30": 3, "cuentas": 4, "aperturas_hoy": 5, "promedio7": 4.5}
    assert res["pantallas"][0] == {"pantalla": "hoy", "personas": 1, "veces": 2, "pct": 100}
    tipos = {n["tipo"]: n for n in res["notificaciones"]}
    assert tipos["chat"]["enviadas"] == 1 and tipos["chat"]["tocadas"] == 2 and tipos["grupo"]["enviadas"] == 1
    assert tipos["coach"]["enviadas"] == 1 and tipos["social"]["enviadas"] is None
    nombres = {f["id"]: f for f in res["filas"]}
    assert nombres[a]["nombre"] == "tú" and nombres[b]["nombre"] == f"Persona {b}"
    assert nombres[b]["dias_activos"] == 2 and nombres[b]["aperturas"] == 6 and nombres[b]["por_dia"] == 3.0
    assert nombres[b]["ultimo"] == "2026-11-25" and nombres[b]["pantallas"] == [("plan", 1)] and nombres[b]["tocadas"] == 2
    assert nombres[b]["chat"] == 0 and nombres[b]["semanas"] == 1 and nombres[b]["a_mano"] is True
    assert nombres[c]["sinc"] == "2026-11-20" and nombres[c]["a_mano"] is False
    assert d not in nombres and res["sin_entrar"] == 1
    assert res["salud"]["atrasadas"] == 1 and res["salud"]["suscritas"] == 1 and res["salud"]["instalada"] == 1
    assert res["sirve"]["semanas_completas"] == 1 and res["sirve"]["corridas_mano"] > 0
    assert [e["paso"] for e in res["embudo"]][-1] == "entro" and res["embudo"][3]["n"] == 4   # los 4 tienen plan
    assert "Persona" in r.text and "tú" in r.text


def test_dias_raro_y_selector(web_ctx):
    _, _, _, _, cl = _sembrar(web_ctx)
    assert uso.dias_de("7") == 7 and uso.dias_de("90") == 90 and uso.dias_de("5") == 30 and uso.dias_de(None) == 30 and uso.dias_de("x") == 30
    for q in ("7", "90", "5", "abc", ""):
        assert cl.get(f"/admin/uso?dias={q}").status_code == 200
    assert cl.get("/admin/uso?dias=7").text.count('class="uso-fila"') >= 7
    assert len(re.findall(r'<div class="uso-fila"><span class="uso-et">2026-', cl.get("/admin/uso?dias=7").text)) == 7


def test_sin_correos_ni_nombres(web_ctx):
    _, _, _, _, cl = _sembrar(web_ctx)
    for dias in ("7", "30", "90"):
        html = cl.get(f"/admin/uso?dias={dias}").text
        for prohibido in ("@x.com", "@example.com", "bea-secreta", "carlos-secreto", "dormida", "Ana", "Prueba", "c/garmin"):
            assert prohibido not in html


def test_retencion_con_datos(web_ctx):
    a, b, _, _, _ = _sembrar(web_ctx)
    with web_ctx.sesiones() as db:
        db.get(Usuario, b).creado = datetime(2026, 11, 9, 12)   # alta el lunes 9: semana 1 = 16 al 22
        _uso(db, b, date(2026, 11, 17), "abrir")
        db.commit()
        res = uso.resumen(db, DIA, 90, a)
    fila = next(s for s in res["retencion"] if s["lunes"] == "2026-11-09")
    assert fila["creadas"] == 1 and fila["celdas"][1] == {"entran": 1, "de": 1} and fila["celdas"][4] is None


def test_pocas_consultas_con_30_cuentas(web_ctx):
    a, _, _, _, cl = _sembrar(web_ctx)

    def consultas():
        n = []
        escuchar = lambda *x: n.append(1)   # noqa: E731
        with web_ctx.sesiones() as db:
            sa.event.listen(db.get_bind(), "before_cursor_execute", escuchar)
            try:
                uso.resumen(db, DIA, 30, a)
            finally:
                sa.event.remove(db.get_bind(), "before_cursor_execute", escuchar)
        return len(n)
    antes = consultas()
    with web_ctx.sesiones() as db:
        for i in range(30):
            u = Usuario(correo=f"p{i}@x.com", creado=datetime(2026, 11, 1))
            db.add(u)
            db.flush()
            for k in range(10):
                _uso(db, u.id, DIA - timedelta(days=k), "abrir", 2)
                _uso(db, u.id, DIA - timedelta(days=k), "p:hoy")
            db.add(Plan(usuario_id=u.id, plan={}))
        db.commit()
    assert antes <= 30
    assert consultas() == antes   # 30 cuentas más no agregan ni una consulta
    assert cl.get("/admin/uso").status_code == 200
