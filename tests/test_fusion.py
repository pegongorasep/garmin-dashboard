"""Accounts C3 (web/fusion.py): classification completeness, who stays, refusals, what moves, exact undo."""
from datetime import date, timedelta

import pytest
from sqlalchemy import select

from web import auth, fusion, grupos
from web.modelos import (ActividadManual, CorreoCuenta, Dispositivo, Fusion, Grupo, MiembroGrupo, Plan, Sesion, SuscripcionPush, Usuario,
                         ahora)


def _u(db, correo, datos=0, **kw):
    u = Usuario(correo=correo, nombre="N", apellido="A", creado=kw.pop("creado", ahora()), **kw)
    db.add(u)
    db.flush()
    for i in range(datos):
        db.add(ActividadManual(usuario_id=u.id, fecha=date(2026, 11, 1) + timedelta(days=i), tipo="correr", distancia_m=5000, duracion_s=1800))
    db.commit()
    return u


def _estado(db, *ids):
    """Everything the undo must restore, per account."""
    out = {}
    for i in ids:
        u = db.get(Usuario, i)
        out[i] = {"correo": u.correo, "google": u.google_sub, "apple": u.apple_sub, "fusionada": u.fusionada_en,
                  "extras": sorted(c.correo for c in db.scalars(select(CorreoCuenta).where(CorreoCuenta.usuario_id == i))),
                  "disp": sorted(d.token for d in db.scalars(select(Dispositivo).where(Dispositivo.usuario_id == i))),
                  "push": sorted(d.endpoint for d in db.scalars(select(SuscripcionPush).where(SuscripcionPush.usuario_id == i))),
                  "grupos": sorted((m.grupo_id, m.rol) for m in db.scalars(select(MiembroGrupo).where(MiembroGrupo.usuario_id == i)))}
    return out


def test_every_table_with_a_user_fk_is_classified():
    tablas = fusion.tablas_con_usuario()
    assert tablas == set(fusion.CLASIFICACION), (tablas ^ set(fusion.CLASIFICACION))
    assert set(fusion.CLASIFICACION.values()) <= {"vacia", "datos", "contenido"}
    assert {t for t, c in fusion.CLASIFICACION.items() if c == "contenido"} == set(fusion._CONTENIDO)


def test_data_classification(web_ctx):
    with web_ctx.sesiones() as db:
        vacia, con = _u(db, "v@x.com"), _u(db, "c@x.com", datos=1)
        db.add(Plan(usuario_id=vacia.id, plan={}))   # plan generated at sign-up (version 1) does not count
        db.add(Dispositivo(usuario_id=vacia.id, sesion_id="s", token="t", plataforma="android"))
        db.commit()
        assert not fusion.tiene_datos(db, vacia) and fusion.tiene_datos(db, con)
        db.get(Plan, vacia.id).version = 2
        db.commit()
        assert fusion.tiene_datos(db, vacia)
        r = fusion.resumen(db, con)
        assert r["actividades"] == 1 and r["km"] == 5.0 and r["tiene_datos"]


def test_decidir(web_ctx):
    with web_ctx.sesiones() as db:
        viejo = _u(db, "o@x.com", creado=ahora() - timedelta(days=9))
        nuevo = _u(db, "n@x.com")
        assert fusion.decidir(db, nuevo, viejo)[:2] == (viejo, nuevo) and not fusion.decidir(db, nuevo, viejo)[2]   # neither: older
        d = _u(db, "d@x.com", datos=1)
        assert fusion.decidir(db, nuevo, d)[:2] == (d, nuevo) and fusion.decidir(db, d, nuevo)[:2] == (d, nuevo)   # one: that one, any side
        d2 = _u(db, "d2@x.com", datos=3)
        q, a, ambos = fusion.decidir(db, d, d2)
        assert (q, a, ambos) == (d2, d, True)


def test_refusals(web_ctx):
    with web_ctx.sesiones() as db:
        a, b = _u(db, "a@x.com", google_sub="g1"), _u(db, "b@x.com", google_sub="g2")
        assert fusion.razon_rechazo(db, a, a) == "misma"
        assert fusion.razon_rechazo(db, a, b) == "google_distinto"
        c = _u(db, "c@x.com", apple_sub="p1")
        d = _u(db, "d@x.com", apple_sub="p2")
        assert fusion.razon_rechazo(db, c, d) == "apple_distinto"
        assert fusion.razon_rechazo(db, _u(db, "e@x.com"), _u(db, "t@x.test")) == "prueba"
        assert fusion.razon_rechazo(db, _u(db, "s@x.com", suspendido=ahora()), _u(db, "s2@x.com")) == "suspendida"
        assert fusion.razon_rechazo(db, _u(db, "ad@x.com", es_admin=True), _u(db, "ad2@x.com")) == "admin"
        assert fusion.razon_rechazo(db, _u(db, "bo@x.com", borrado=ahora()), _u(db, "bo2@x.com")) == "borrada"
        assert fusion.razon_rechazo(db, _u(db, "fu@x.com", fusionada_en=a.id), _u(db, "fu2@x.com")) == "fusionada"
        e1, e2 = _u(db, "pedro@example.com"), _u(db, "z@x.com")
        assert fusion.razon_rechazo(db, e1, e2, web_ctx.settings) == "admin"   # admin_correo of the settings
        with pytest.raises(fusion.FusionError) as e:
            fusion.fusionar(db, c, d, "correo")
        assert e.value.codigo == "apple_distinto" and db.get(Usuario, d.id).fusionada_en is None


def test_merge_moves_sign_in_ways_and_undo_restores_exactly(web_ctx):
    with web_ctx.sesiones() as db:
        q, a = _u(db, "q@x.com", datos=2), _u(db, "a@x.com", datos=1, google_sub="gA", apple_sub="aA")
        auth.agregar_correo(db, a, "a2@x.com")
        auth.agregar_correo(db, q, "q2@x.com")
        db.add_all([Dispositivo(usuario_id=a.id, sesion_id="s1", token="tok", plataforma="ios"),
                    SuscripcionPush(usuario_id=a.id, sesion_id="s1", endpoint="e1", p256dh="p", auth="a")])
        db.add(Sesion(id="ses-a", usuario_id=a.id, expira=ahora() + timedelta(days=1)))
        db.commit()
        antes = _estado(db, q.id, a.id)
        f = fusion.fusionar(db, q, a, "correo")
        assert f.token and f.deshacer_token_hash == auth.hash_token(f.token)
        despues = _estado(db, q.id, a.id)
        assert despues[q.id]["extras"] == ["a2@x.com", "a@x.com", "q2@x.com"] and despues[q.id]["google"] == "gA" and despues[q.id]["apple"] == "aA"
        assert despues[q.id]["disp"] == ["tok"] and despues[q.id]["push"] == ["e1"]
        assert despues[a.id]["fusionada"] == q.id and despues[a.id]["correo"] == f"fusionada+{a.id}@invalid" and despues[a.id]["google"] is None
        assert db.get(Sesion, "ses-a") is None
        assert db.scalar(select(sa_count()).where(ActividadManual.usuario_id == a.id)) == 1   # data untouched
        # every old way in now leads to the account that stays
        for c in ("a@x.com", "a2@x.com", "q@x.com"):
            assert auth.buscar_por_correo(db, c).id == q.id
        assert fusion.razon_rechazo(db, q, a) == "fusionada"
        fusion.deshacer(db, f)
        assert _estado(db, q.id, a.id) == antes
        with pytest.raises(fusion.FusionError) as e:
            fusion.deshacer(db, db.get(Fusion, f.id))
        assert e.value.codigo == "ya_deshecha"
        assert fusion.fusion_por_token(db, f.token) is None


def sa_count():
    import sqlalchemy as sa
    return sa.func.count(ActividadManual.id)


def _grupo(db, nombre, *usuarios):
    g = Grupo(nombre=nombre)
    db.add(g)
    db.flush()
    for i, u in enumerate(usuarios):
        db.add(MiembroGrupo(grupo_id=g.id, usuario_id=u.id, rol="admin" if i == 0 else "miembro", unido=ahora() + timedelta(seconds=i)))
    db.commit()
    return g.id


def test_groups_already_member_reassigned_and_full(web_ctx):
    with web_ctx.sesiones() as db:
        q, a, otro = _u(db, "q@x.com", datos=2), _u(db, "a@x.com"), _u(db, "o@x.com")
        comun = _grupo(db, "comun", q, a, otro)       # queda is in: the absorbed leaves
        solo_a = _grupo(db, "solo_a", otro, a)        # moves to queda
        antes = _estado(db, q.id, a.id)
        f = fusion.fusionar(db, q, a, "correo")
        est = _estado(db, q.id, a.id)
        assert est[a.id]["grupos"] == [] and (solo_a, "miembro") in est[q.id]["grupos"] and (comun, "admin") in est[q.id]["grupos"]
        acc = {g.get("grupo_id"): g["accion"] for g in f.movido["grupos"]}
        assert acc == {comun: "ya_esta", solo_a: "pasa"}
        fusion.deshacer(db, f)
        assert _estado(db, q.id, a.id) == antes


def test_groups_over_the_cap_leave_and_sole_member_refuses(web_ctx):
    with web_ctx.sesiones() as db:
        q, a, otro = _u(db, "q@x.com", datos=2), _u(db, "a@x.com"), _u(db, "o@x.com")
        for i in range(grupos.MAX_GRUPOS):
            _grupo(db, f"q{i}", q, otro)
        g = _grupo(db, "g", otro, a)    # does not fit under queda's cap: the absorbed leaves, the group stays (otro is in it)
        antes = _estado(db, q.id, a.id)
        f = fusion.fusionar(db, q, a, "correo")
        assert [x["accion"] for x in f.movido["grupos"]] == ["sale"] and db.get(Grupo, g) is not None
        fusion.deshacer(db, f)
        assert _estado(db, q.id, a.id) == antes
        b = _u(db, "b@x.com")
        _grupo(db, "sola", b)   # b is the only member and queda is full: refuse, never orphan the group
        assert fusion.razon_rechazo(db, q, b) == "grupo_unico"


def test_undo_refuses_when_original_email_was_taken(web_ctx):
    with web_ctx.sesiones() as db:
        q, a = _u(db, "q@x.com", datos=2), _u(db, "a@x.com")
        f = fusion.fusionar(db, q, a, "correo")
        db.delete(db.scalar(select(CorreoCuenta).where(CorreoCuenta.correo == "a@x.com")))   # the person removed it
        db.commit()
        _u(db, "a@x.com")   # someone else took it
        with pytest.raises(fusion.FusionError) as e:
            fusion.deshacer(db, f)
        assert e.value.codigo == "no_se_puede" and db.get(Usuario, a.id).fusionada_en == q.id


def test_spent_proof_cannot_merge_twice(web_ctx):
    with web_ctx.sesiones() as db:
        q, a = _u(db, "q@x.com", datos=2), _u(db, "a@x.com")
        p = fusion.crear_prueba_sub(db, q, "google", "sub", None)
        fusion.fusionar(db, q, a, "google", prueba=p)
        db.refresh(p)
        assert p.usada_en is not None
        b = _u(db, "b@x.com")
        with pytest.raises(fusion.FusionError) as e:
            fusion.fusionar(db, q, b, "google", prueba=p)
        assert e.value.codigo == "prueba_vencida"
