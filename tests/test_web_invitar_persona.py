"""Usernames U3/U4: invite to a group by search (permission, refusals, silence about declines, accept = link rules, push, cleanup)."""
import io
import json
import zipfile
from datetime import timedelta

import sqlalchemy as sa

from ayudas import csrf_de
from test_web_avisos_grupo import suscribir
from test_web_viaje_grupo import Mundo
from web import fusion, grupos, push, uso
from web.modelos import (Bloqueo, Grupo, InvitacionPersona, MiembroGrupo, NotificacionApagada, Usuario, ahora)


def persona(m, nombre, correo=None, **kw):
    """A person outside the group with a session; returns (id, @username)."""
    with m.ctx.sesiones() as db:
        uid = m.nuevo(db, nombre, unir=False)
        u = db.get(Usuario, uid)
        if correo:
            u.correo = correo
        for k, v in kw.items():
            setattr(u, k, v)
        db.commit()
        return uid, u.usuario


def invitar(m, quien, usuario, gid=None):
    cl = m.cl[quien]
    return cl.post(f"/api/grupos/{gid or m.gid}/invitar-persona", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "usuario": usuario})


def responder(m, quien, inv_id, aceptar=True, **extra):
    cl = m.cl[quien]
    return cl.post(f"/api/invitaciones/{inv_id}/{'aceptar' if aceptar else 'rechazar'}", data={"csrf": csrf_de(cl.get("/grupos/nuevo").text), "json": "1", **extra})


def filas(m, **donde):
    with m.ctx.sesiones() as db:
        return list(db.scalars(sa.select(InvitacionPersona).filter_by(**donde).order_by(InvitacionPersona.id)))


def mundo(web_ctx):
    return Mundo(web_ctx)


def test_permission_any_member_not_outsiders_needs_session_and_csrf(web_ctx):
    m = mundo(web_ctx)
    _, d = persona(m, "Dani")
    assert invitar(m, "Beto", d).status_code == 200          # a plain member can (same as the link)
    _, otro = persona(m, "Elena")
    assert invitar(m, "Dani", otro).status_code == 404       # not a member of the group
    assert web_ctx.cliente().post(f"/api/grupos/{m.gid}/invitar-persona", data={"usuario": d}).status_code in (401, 403)
    cl = m.cl["Ana"]
    assert cl.post(f"/api/grupos/{m.gid}/invitar-persona", data={"csrf": "mal", "usuario": otro}).status_code == 403


def test_refusals_unknown_blocked_test_account_demo_member_full(web_ctx):
    m = mundo(web_ctx)
    assert invitar(m, "Ana", "nadie.existe").status_code == 404
    assert invitar(m, "Ana", "ana.p").status_code == 404                      # yourself
    bid, b = persona(m, "Bloq")
    with m.ctx.sesiones() as db:
        db.add(Bloqueo(bloqueador_id=bid, bloqueado_id=m.ids["Ana"]))
        db.commit()
    assert invitar(m, "Ana", b).status_code == 404                            # blocked either way
    cid, c = persona(m, "Cara")
    with m.ctx.sesiones() as db:
        db.add(Bloqueo(bloqueador_id=m.ids["Beto"], bloqueado_id=cid))
        db.commit()
    assert invitar(m, "Beto", c).status_code == 404
    _, t = persona(m, "Prueba", correo="p@x.test")
    assert invitar(m, "Ana", t).status_code == 404                            # .test <-> real
    with m.ctx.sesiones() as db:
        beto = db.get(Usuario, m.ids["Beto"]).usuario
    assert invitar(m, "Ana", beto).status_code == 409
    # demo group sealed: a real person is never invited into a group with demo members
    did, d = persona(m, "Demo", correo="d@demo.test")
    with m.ctx.sesiones() as db:
        db.add(MiembroGrupo(grupo_id=m.gid, usuario_id=did))
        db.commit()
    _, real = persona(m, "Real")
    assert invitar(m, "Ana", real).status_code == 404
    assert filas(m) == []


def test_group_full_refuses(web_ctx):
    m = mundo(web_ctx)
    with m.ctx.sesiones() as db:
        for i in range(grupos.MAX_MIEMBROS - 3):
            db.add(MiembroGrupo(grupo_id=m.gid, usuario_id=m.nuevo(db, f"Rel{i}", unir=False)))
        db.commit()
    _, d = persona(m, "Dani")
    assert invitar(m, "Ana", d).status_code == 409 and filas(m) == []


def test_duplicate_and_recent_decline_answer_the_same_as_a_send(web_ctx):
    m = mundo(web_ctx)
    did, d = persona(m, "Dani")
    primero = invitar(m, "Ana", d)
    assert primero.status_code == 200 and primero.json() == {"estado": "enviada"}
    assert invitar(m, "Beto", d).json() == primero.json() and len(filas(m)) == 1          # pending: no second row
    inv = filas(m)[0]
    assert responder(m, "Dani", inv.id, aceptar=False).json() == {"estado": "rechazada"}
    again = invitar(m, "Ana", d)
    assert again.status_code == 200 and again.json() == primero.json()                    # identical answer, nothing revealed
    assert [i.estado for i in filas(m)] == ["rechazada"]                                   # ...and nothing created
    with m.ctx.sesiones() as db:
        db.get(InvitacionPersona, inv.id).respondida = ahora() - timedelta(days=31)
        db.commit()
    assert invitar(m, "Ana", d).status_code == 200 and [i.estado for i in filas(m)] == ["rechazada", "pendiente"]


def test_search_marks_pending_as_sent_never_declined(web_ctx):
    m = mundo(web_ctx)
    did, d = persona(m, "Dani")
    q = lambda: m.cl["Ana"].get("/api/personas/buscar", params={"q": d, "grupo_id": m.gid}).json()["personas"][0]
    assert q()["invitada"] is False
    invitar(m, "Ana", d)
    assert q()["invitada"] is True
    responder(m, "Dani", filas(m)[0].id, aceptar=False)
    assert q()["invitada"] is False


def test_twenty_per_day(web_ctx):
    m = mundo(web_ctx)
    for i in range(21):
        _, u = persona(m, f"Pers{i}")
        r = invitar(m, "Ana", u)
        assert r.status_code == (200 if i < 20 else 429), i
    assert len(filas(m)) == 20


def test_list_accept_joins_with_link_rules_and_starts_group(web_ctx):
    m = mundo(web_ctx)
    did, d = persona(m, "Dani")
    invitar(m, "Ana", d)
    lista = m.cl["Dani"].get("/api/invitaciones").json()["invitaciones"]
    assert lista == [{"id": filas(m)[0].id, "grupo_id": m.gid, "grupo": "Los Fieras", "de": "Ana P", "miembros": 3}]
    assert m.cl["Ana"].get("/api/invitaciones").json()["invitaciones"] == []
    r = responder(m, "Dani", lista[0]["id"])
    assert r.status_code == 200 and r.json() == {"estado": "aceptada", "grupo_id": m.gid}
    with m.ctx.sesiones() as db:
        assert db.scalar(sa.select(MiembroGrupo.id).where(MiembroGrupo.grupo_id == m.gid, MiembroGrupo.usuario_id == did))
    assert [i.estado for i in filas(m)] == ["aceptada"]
    assert responder(m, "Dani", lista[0]["id"]).status_code == 404                       # one answer only


def test_only_the_invitee_can_answer(web_ctx):
    m = mundo(web_ctx)
    _, d = persona(m, "Dani")
    persona(m, "Elena")
    invitar(m, "Ana", d)
    iid = filas(m)[0].id
    assert responder(m, "Elena", iid).status_code == 404 and responder(m, "Beto", iid, aceptar=False).status_code == 404
    assert filas(m)[0].estado == "pendiente"


def test_accept_refused_full_too_many_groups_no_name(web_ctx):
    m = mundo(web_ctx)
    did, d = persona(m, "Dani")
    invitar(m, "Ana", d)
    iid = filas(m)[0].id
    with m.ctx.sesiones() as db:                                                           # no surname
        db.get(Usuario, did).apellido = None
        db.commit()
    r = responder(m, "Dani", iid)
    assert r.status_code == 409 and r.json()["estado"] == "nombre"
    with m.ctx.sesiones() as db:
        db.get(Usuario, did).apellido = "X"
        for i in range(grupos.MAX_GRUPOS):
            g = Grupo(nombre=f"G{i}")
            db.add(g)
            db.flush()
            db.add(MiembroGrupo(grupo_id=g.id, usuario_id=did))
        db.commit()
    r = responder(m, "Dani", iid)
    assert r.status_code == 403 and r.json()["estado"] == "muchos"
    with m.ctx.sesiones() as db:
        db.execute(sa.delete(MiembroGrupo).where(MiembroGrupo.usuario_id == did))
        for i in range(grupos.MAX_MIEMBROS - 3):
            db.add(MiembroGrupo(grupo_id=m.gid, usuario_id=m.nuevo(db, f"Rel{i}", unir=False)))
        db.commit()
    r = responder(m, "Dani", iid)
    assert r.status_code == 403 and r.json()["estado"] == "lleno"
    assert filas(m)[0].estado == "pendiente"                                               # still there for later


def test_accept_into_demo_group_is_closed_to_real_people(web_ctx):
    m = mundo(web_ctx)
    _, d = persona(m, "Dani")
    invitar(m, "Ana", d)
    with m.ctx.sesiones() as db:                                                           # a demo member shows up afterwards
        did = m.nuevo(db, "Demo", unir=False)
        db.get(Usuario, did).correo = "x@demo.test"
        db.add(MiembroGrupo(grupo_id=m.gid, usuario_id=did))
        db.commit()
    assert responder(m, "Dani", filas(m)[0].id).status_code == 404


def test_decline_is_silent_no_push_to_the_inviter(web_ctx):
    m = mundo(web_ctx)
    suscribir(web_ctx, m.ids["Ana"], "a")
    _, d = persona(m, "Dani")
    invitar(m, "Ana", d)
    antes = len(web_ctx.push_enviados)
    assert responder(m, "Dani", filas(m)[0].id, aceptar=False).status_code == 200
    assert len(web_ctx.push_enviados) == antes and m.cl["Ana"].get("/api/invitaciones").json()["invitaciones"] == []


def test_expired_invitation_disappears_and_cannot_be_accepted(web_ctx):
    m = mundo(web_ctx)
    _, d = persona(m, "Dani")
    invitar(m, "Ana", d)
    iid = filas(m)[0].id
    with m.ctx.sesiones() as db:
        db.get(InvitacionPersona, iid).vence = ahora() - timedelta(minutes=1)
        db.commit()
    assert m.cl["Dani"].get("/api/invitaciones").json()["invitaciones"] == []
    assert responder(m, "Dani", iid).status_code == 404 and filas(m)[0].estado == "vencida"
    assert invitar(m, "Ana", d).status_code == 200 and len(filas(m)) == 2                  # a new one is possible


def test_invitation_expires_in_30_days(web_ctx):
    m = mundo(web_ctx)
    _, d = persona(m, "Dani")
    invitar(m, "Ana", d)
    i = filas(m)[0]
    assert timedelta(days=29, hours=23) < i.vence - i.creada <= timedelta(days=30)


def test_push_goes_with_type_and_url_and_respects_the_toggle(web_ctx, monkeypatch):
    m = mundo(web_ctx)
    textos = []
    real = push.armar_payload
    monkeypatch.setattr(push, "armar_payload", lambda t, c, u, g: (textos.append((t, c, u, g)), real(t, c, u, g))[1])
    did, d = persona(m, "Dani")
    eid, e = persona(m, "Elena")
    suscribir(web_ctx, did, "d")
    suscribir(web_ctx, eid, "e")
    with m.ctx.sesiones() as db:
        db.add(NotificacionApagada(usuario_id=eid, tipo="invitacion_grupo"))
        db.commit()
    invitar(m, "Ana", d)
    invitar(m, "Ana", e)
    assert sorted(x.endpoint[-1] for x in web_ctx.push_enviados) == ["d"]                  # Elena muted the type
    assert "invitacion_grupo" in push.TIPOS
    assert len(textos) == 1 and textos[0][1:3] == ("Ana te invita a Los Fieras", "/#viaje") and textos[0][3].startswith("invitacion-")
    assert uso.evento_valido("push:invitacion_grupo")
    invitar(m, "Ana", d)                                                                   # duplicate: no second push
    assert len(web_ctx.push_enviados) == 1


def test_toggle_listed_in_notificaciones_page(web_ctx):
    m = mundo(web_ctx)
    html = m.cl["Ana"].get("/notificaciones").text
    assert 'name="invitacion_grupo"' in html


def test_leave_remove_pause_and_delete_group_cancel_pending(web_ctx):
    m = mundo(web_ctx)
    _, d1 = persona(m, "Dani")
    _, d2 = persona(m, "Elena")
    _, d3 = persona(m, "Fran")
    _, d4 = persona(m, "Gina")
    invitar(m, "Beto", d1)
    invitar(m, "Carla", d2)
    invitar(m, "Beto", d4)
    invitar(m, "Ana", d3)
    tok = lambda q: csrf_de(m.cl[q].get("/grupos/nuevo").text)
    m.cl["Beto"].post(f"/grupos/{m.gid}/pausar", data={"csrf": tok("Beto"), "pausado": "1"})
    assert {i.estado for i in filas(m, de_id=m.ids["Beto"])} == {"cancelada"}
    assert [i.estado for i in filas(m, de_id=m.ids["Carla"])] == ["pendiente"]
    m.cl["Ana"].post(f"/grupos/{m.gid}/quitar/{m.ids['Carla']}", data={"csrf": tok("Ana")})   # removed: what Carla sent is cancelled
    assert [i.estado for i in filas(m, de_id=m.ids["Carla"])] == ["cancelada"]
    assert [i.estado for i in filas(m, de_id=m.ids["Ana"])] == ["pendiente"]
    m.cl["Ana"].post(f"/grupos/{m.gid}/salir", data={"csrf": tok("Ana")})
    assert [i.estado for i in filas(m, de_id=m.ids["Ana"])] == ["cancelada"]
    m.cl["Beto"].post(f"/grupos/{m.gid}/salir", data={"csrf": tok("Beto")})                    # last member: the group is deleted with its rows
    assert filas(m) == []


def test_pages_render_the_panel_and_the_pending_card(web_ctx):
    m = mundo(web_ctx)
    html = m.cl["Ana"].get(f"/grupos/{m.gid}").text
    assert 'id="inv-panel"' in html and "invitar_persona.js" in html and 'id="grupo-liga"' in html
    _, d = persona(m, "Dani")
    invitar(m, "Ana", d)
    pagina = m.cl["Dani"].get("/grupos").text
    assert "Los Fieras" in pagina and f"/api/invitaciones/{filas(m)[0].id}/aceptar" in pagina
    cl = m.cl["Dani"]
    r = cl.post(f"/api/invitaciones/{filas(m)[0].id}/aceptar", data={"csrf": csrf_de(cl.get("/grupos").text)}, follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/grupos"
    assert [i.estado for i in filas(m)] == ["aceptada"]



def test_delete_account_removes_sent_and_received_and_download_lists_them(web_ctx):
    m = mundo(web_ctx)
    did, d = persona(m, "Dani")
    invitar(m, "Ana", d)
    r = m.cl["Dani"].get("/privacidad/mis-datos/descargar")
    inv = json.loads(zipfile.ZipFile(io.BytesIO(r.content)).read("invitaciones.json"))
    assert inv["enviadas"] == [] and [(x["grupo"], x["persona"], x["estado"]) for x in inv["recibidas"]] == [("Los Fieras", "Ana P", "pendiente")]
    r = m.cl["Ana"].get("/privacidad/mis-datos/descargar")
    assert len(json.loads(zipfile.ZipFile(io.BytesIO(r.content)).read("invitaciones.json"))["enviadas"]) == 1
    tok = csrf_de(m.cl["Dani"].get("/privacidad/mis-datos").text)
    m.cl["Dani"].post("/privacidad/mis-datos/borrar", data={"csrf": tok, "confirmar": "BORRAR"})
    assert filas(m) == []
    _, e = persona(m, "Elena")
    invitar(m, "Ana", e)
    tok = csrf_de(m.cl["Ana"].get("/privacidad/mis-datos").text)
    m.cl["Ana"].post("/privacidad/mis-datos/borrar", data={"csrf": tok, "confirmar": "BORRAR"})
    assert filas(m) == []


def test_merge_cancels_pending_of_the_absorbed_account(web_ctx):
    m = mundo(web_ctx)
    aid, _ = persona(m, "Absorbida")
    qid, _ = persona(m, "Queda")
    _, d = persona(m, "Dani")
    with m.ctx.sesiones() as db:
        db.add(MiembroGrupo(grupo_id=m.gid, usuario_id=aid))
        db.commit()
    invitar(m, "Absorbida", d)                  # sent by the absorbed account
    with m.ctx.sesiones() as db:
        u = db.get(Usuario, aid)
        db.add(InvitacionPersona(grupo_id=m.gid, de_id=m.ids["Ana"], para_id=aid, vence=ahora() + timedelta(days=5)))   # received by it
        db.commit()
        f = fusion.fusionar(db, db.get(Usuario, qid), u, "correo")
        assert len(f.movido["invitaciones_canceladas"]) == 2
    assert {i.estado for i in filas(m)} == {"cancelada"}
    assert "invitaciones_persona" in fusion.CLASIFICACION


def test_admin_usage_counts_sent_and_accepted_per_day(web_ctx):
    m = mundo(web_ctx)
    _, d = persona(m, "Dani")
    _, e = persona(m, "Elena")
    invitar(m, "Ana", d)
    invitar(m, "Ana", e)
    responder(m, "Dani", filas(m)[0].id)
    with m.ctx.sesiones() as db:
        r = uso.resumen(db, ahora().date(), 7)
    assert r["invitaciones"] == [{"dia": ahora().date().isoformat(), "enviadas": 2, "aceptadas": 1}]