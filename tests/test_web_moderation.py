"""Moderation M1: reporting, hiding for the reporter only, the admin queue and account export/delete."""
import io
import json
import zipfile

from ayudas import act, csrf_de, falso_calcular, ids_feed, post_grupos as post, tres, uid_de
from web import cuenta, feed
from web.modelos import ChatMensaje, Comentario, MiembroGrupo, Reporte, Sesion, Usuario


def mensaje(web_ctx, cl, gid, texto="eres feo"):
    r = post(cl, f"/api/grupos/{gid}/chat", texto=texto)
    assert r.status_code == 200
    return r.json()["id"]


def chat_ids(cl, gid):
    return [m["id"] for m in cl.get(f"/api/grupos/{gid}/chat").json()["mensajes"]]


def reportar(cl, tipo, id_, motivo="ofensivo", **extra):
    return post(cl, "/api/reportes", tipo=tipo, id=str(id_), motivo=motivo, **extra)


def hacer_admin(web_ctx, correo):
    with web_ctx.sesiones() as db:
        db.query(Usuario).filter_by(correo=correo).one().es_admin = True
        db.commit()


def test_reportar_mensaje_se_oculta_solo_para_quien_reporta(web_ctx):
    a, b, c, gid = tres(web_ctx)
    mid = mensaje(web_ctx, a, gid)
    assert mid in chat_ids(b, gid)
    r = reportar(b, "chat_mensaje", mid, nota="  mal  ")
    assert r.status_code == 200 and r.json() == {"ok": True, "repetido": False}
    assert mid not in chat_ids(b, gid)   # gone for the reporter
    assert mid in chat_ids(a, gid)       # still there for the author
    with web_ctx.sesiones() as db:
        rep = db.query(Reporte).one()
        assert (rep.tipo, rep.motivo, rep.nota, rep.estado) == ("chat_mensaje", "ofensivo", "mal", "abierto")
        assert rep.reportado_id == uid_de(web_ctx, "a@x.com") and rep.grupo_id == gid


def test_idempotente_y_validaciones(web_ctx):
    a, b, c, gid = tres(web_ctx)
    mid = mensaje(web_ctx, a, gid)
    assert reportar(b, "chat_mensaje", mid, "spam").status_code == 200
    assert reportar(b, "chat_mensaje", mid, "otro").json()["repetido"] is True
    with web_ctx.sesiones() as db:
        assert db.query(Reporte).count() == 1
    m2 = mensaje(web_ctx, a, gid, "otro")
    assert reportar(b, "chat_mensaje", m2, "raro").status_code == 400
    assert reportar(b, "chat_mensaje", m2, nota="x" * 501).status_code == 400
    assert reportar(b, "otra_cosa", m2).status_code == 404
    assert reportar(a, "chat_mensaje", m2).status_code == 400   # your own
    assert reportar(a, "persona", uid_de(web_ctx, "a@x.com")).status_code == 400
    assert web_ctx.cliente().post("/api/reportes", data={}).status_code in (401, 403)


def test_permisos_404(web_ctx):
    a, b, c, gid = tres(web_ctx)   # c is outside the group
    mid = mensaje(web_ctx, a, gid)
    assert reportar(c, "chat_mensaje", mid).status_code == 404
    assert reportar(c, "persona", uid_de(web_ctx, "a@x.com")).status_code == 404
    assert reportar(b, "chat_mensaje", 99999).status_code == 404
    assert reportar(b, "chat_foto", mid).status_code == 404   # no photo
    with web_ctx.sesiones() as db:
        m = db.get(ChatMensaje, mid)
        m.borrado = True
        db.commit()
    assert reportar(b, "chat_mensaje", mid).status_code == 404   # already deleted
    assert reportar(b, "comentario", 12345).status_code == 404


def test_reportar_persona_la_oculta(web_ctx):
    a, b, c, gid = tres(web_ctx)
    ua = uid_de(web_ctx, "a@x.com")
    mid = mensaje(web_ctx, a, gid)
    assert b.get(f"/api/juntos/persona/{ua}").status_code in (200, 404)
    assert reportar(b, "persona", ua, "spam").status_code == 200
    assert mid not in chat_ids(b, gid)
    assert b.get(f"/api/juntos/persona/{ua}").status_code == 404
    assert mid in chat_ids(a, gid)


def test_rate_limit(web_ctx):
    a, b, c, gid = tres(web_ctx)
    ids = [mensaje(web_ctx, a, gid, f"m{i}") for i in range(11)]
    assert all(reportar(b, "chat_mensaje", i).status_code == 200 for i in ids[:10])
    assert reportar(b, "chat_mensaje", ids[10]).status_code == 429


def test_comentario(web_ctx, monkeypatch):
    a, b, c, gid = tres(web_ctx)
    ua = uid_de(web_ctx, "a@x.com")
    monkeypatch.setattr(feed.calculo, "calcular_base", falso_calcular({ua: [(1, act())]}))
    clave = next(x["clave"] for x in ids_feed(a)["items"] if x["usuario_id"] == ua)
    token = csrf_de(b.get("/grupos/nuevo").text)
    assert b.post("/api/juntos/comentar", data={"csrf": token, "dueno": ua, "clave": clave, "texto": "grosería"}).status_code == 200
    with web_ctx.sesiones() as db:
        cid = db.query(Comentario).one().id
    lista = lambda cl: cl.get("/api/juntos/comentarios", params={"dueno": ua, "clave": clave}).json()   # noqa: E731
    assert lista(a)["comentarios"][0]["puede_reportar"] is True and lista(b)["comentarios"][0]["puede_reportar"] is False
    assert reportar(b, "comentario", cid).status_code == 400   # your own comment
    assert reportar(c, "comentario", cid).status_code == 404   # outside the group
    assert reportar(a, "comentario", cid, "spam").status_code == 200
    assert lista(a)["n"] == 0 and lista(b)["n"] == 1   # hidden only for the reporter
    assert [x["comentarios"] for x in ids_feed(a)["items"] if x["usuario_id"] == ua] == [0]
    assert [x["comentarios"] for x in ids_feed(b)["items"] if x["usuario_id"] == ua] == [1]
    hacer_admin(web_ctx, "c@x.com")
    assert "grosería" in c.get("/admin/reportes").text
    with web_ctx.sesiones() as db:
        rid = db.query(Reporte).one().id
    assert post(c, f"/admin/reportes/{rid}/borrar").status_code in (200, 303)
    assert lista(b)["n"] == 0   # deleted for everyone


def test_cola_de_admin(web_ctx):
    a, b, c, gid = tres(web_ctx)
    hacer_admin(web_ctx, "c@x.com")
    mid = mensaje(web_ctx, a, gid, "texto ofensivo")
    reportar(b, "chat_mensaje", mid, "ofensivo", nota="no está bien")
    assert b.get("/admin/reportes").status_code == 404 and a.get("/admin/reportes").status_code == 404
    assert web_ctx.cliente().get("/admin/reportes").status_code in (303, 404)
    pag = c.get("/admin/reportes")
    assert pag.status_code == 200 and "texto ofensivo" in pag.text and "no está bien" in pag.text and "b@x.com" in pag.text
    assert 'href="/admin/reportes"' in c.get("/admin").text
    with web_ctx.sesiones() as db:
        rid = db.query(Reporte).one().id
    # a non-admin cannot act (404) and every POST needs the CSRF token
    assert post(b, f"/admin/reportes/{rid}/borrar").status_code == 404
    assert c.post(f"/admin/reportes/{rid}/borrar", data={}).status_code == 403
    # delete the message: it disappears for everyone and the report closes
    assert post(c, f"/admin/reportes/{rid}/borrar").status_code in (200, 303)
    assert mid not in [m["id"] for m in a.get(f"/api/grupos/{gid}/chat").json()["mensajes"] if not m["borrado"]]
    with web_ctx.sesiones() as db:
        r = db.query(Reporte).one()
        assert r.estado == "atendido" and r.resuelto_por == uid_de(web_ctx, "c@x.com") and r.resuelto_en is not None
    assert "texto ofensivo" not in c.get("/admin/reportes").text


def test_sacar_del_grupo_suspender_y_descartar(web_ctx):
    a, b, c, gid = tres(web_ctx)
    hacer_admin(web_ctx, "c@x.com")
    ua, ub = uid_de(web_ctx, "a@x.com"), uid_de(web_ctx, "b@x.com")
    r1 = mensaje(web_ctx, a, gid, "uno")
    reportar(b, "chat_mensaje", r1)
    with web_ctx.sesiones() as db:
        rid = db.query(Reporte).one().id
    assert post(c, f"/admin/reportes/{rid}/sacar", grupo_id="99999").status_code == 404   # not one of the offered groups
    assert post(c, f"/admin/reportes/{rid}/sacar", grupo_id=str(gid)).status_code in (200, 303)
    with web_ctx.sesiones() as db:
        assert db.query(MiembroGrupo).filter_by(grupo_id=gid, usuario_id=ua).count() == 0
        assert db.query(Reporte).one().estado == "atendido"
    # suspend: a person reported, their sessions go away and the API rejects them
    with web_ctx.sesiones() as db:
        db.add(Reporte(reportante_id=ua, tipo="persona", objetivo_id=ub, reportado_id=ub, motivo="spam"))
        db.commit()
        rid2 = db.query(Reporte).filter_by(tipo="persona").one().id
    assert b.get("/api/grupos").status_code == 200
    assert post(c, f"/admin/reportes/{rid2}/suspender").status_code in (200, 303)
    assert b.get("/api/grupos").status_code == 401
    with web_ctx.sesiones() as db:
        assert db.query(Usuario).filter_by(id=ub).one().suspendido is not None
        assert db.query(Sesion).filter_by(usuario_id=ub).count() == 0
        assert db.query(Reporte).filter_by(id=rid2).one().estado == "atendido"
    # an admin cannot be suspended
    uc = uid_de(web_ctx, "c@x.com")
    with web_ctx.sesiones() as db:
        db.add(Reporte(reportante_id=ua, tipo="persona", objetivo_id=uc, reportado_id=uc, motivo="otro"))
        db.commit()
        rid3 = db.query(Reporte).filter_by(objetivo_id=uc).one().id
    assert post(c, f"/admin/reportes/{rid3}/suspender").status_code == 404
    assert post(c, f"/admin/reportes/{rid3}/descartar").status_code in (200, 303)
    with web_ctx.sesiones() as db:
        assert db.query(Reporte).filter_by(id=rid3).one().estado == "descartado"


def test_reactivar(web_ctx):
    a, b, c, gid = tres(web_ctx)
    hacer_admin(web_ctx, "c@x.com")
    ua, ub = uid_de(web_ctx, "a@x.com"), uid_de(web_ctx, "b@x.com")
    with web_ctx.sesiones() as db:
        db.add(Reporte(reportante_id=ua, tipo="persona", objetivo_id=ub, reportado_id=ub, motivo="spam"))
        db.commit()
        rid = db.query(Reporte).one().id
    post(c, f"/admin/reportes/{rid}/suspender")
    with web_ctx.sesiones() as db:   # suspension also closed the report: reopen it to try the lift
        db.query(Reporte).one().estado = "abierto"
        db.commit()
    assert post(c, f"/admin/reportes/{rid}/reactivar").status_code in (200, 303)
    with web_ctx.sesiones() as db:
        assert db.query(Usuario).filter_by(id=ub).one().suspendido is None


def test_exportar_y_borrar_cuenta(web_ctx):
    a, b, c, gid = tres(web_ctx)
    ua, ub = uid_de(web_ctx, "a@x.com"), uid_de(web_ctx, "b@x.com")
    mid = mensaje(web_ctx, a, gid)
    reportar(b, "chat_mensaje", mid, "spam", nota="hola")
    with web_ctx.sesiones() as db:
        z = zipfile.ZipFile(io.BytesIO(cuenta.zip_de(db, db.get(Usuario, ub))))
        rep = json.loads(z.read("reportes.json"))
        assert rep == [{"tipo": "chat_mensaje", "motivo": "spam", "nota": "hola", "fecha": rep[0]["fecha"], "estado": "abierto"}]
        za = zipfile.ZipFile(io.BytesIO(cuenta.zip_de(db, db.get(Usuario, ua))))
        assert json.loads(za.read("reportes.json")) == []   # the reported person does not get the reporter's data
        cuenta.borrar_cuenta(db, db.get(Usuario, ub))
        assert db.query(Reporte).count() == 0
