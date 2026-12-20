"""Accounts C3 routes: proof -> preview -> confirm, sign in afterwards, undo link, Google proof, deletion."""
import re
import threading
from datetime import date, timedelta

from ayudas import crear_usuario, csrf_de, entrar, listo
from sqlalchemy import select

from tests.test_web_formas_entrar import _codigo, _pedir, _poner
from tests.test_web_google import activar, empezar, vuelta
from web import auth
from web.modelos import ActividadManual, CorreoCuenta, Fusion, PruebaCorreo, Usuario, ahora


def _con_datos(ctx, correo, n=1):
    uid = crear_usuario(ctx, correo)
    with ctx.sesiones() as db:
        for i in range(n):
            db.add(ActividadManual(usuario_id=uid, fecha=date(2026, 11, 1) + timedelta(days=i), tipo="correr", distancia_m=5000, duracion_s=1800))
        db.commit()
    return uid


def _prueba(ctx, cl, correo):
    _pedir(cl, correo)
    return _poner(cl, _codigo(ctx), correo).headers["location"]   # /cuenta/unir/<id>


def _confirmar(cl, loc, **campos):
    return cl.post(loc, data={"csrf": csrf_de(cl.get(loc).text), **campos})


def _quien(ctx, cl):
    with ctx.sesiones() as db:
        u = auth.usuario_de_sesion(db, cl.cookies.get("sesion"))
        return u.id if u else None


def test_preview_and_csrf(web_ctx):
    uid, cl = listo(web_ctx)   # has data
    crear_usuario(web_ctx, "b@x.com")
    loc = _prueba(web_ctx, cl, "b@x.com")
    t = cl.get(loc).text
    assert "b@x.com" in t and "a@x.com" in t and 'type="radio"' not in t   # only one has data: no choice
    assert cl.post(loc, data={}).status_code == 403
    assert web_ctx.cliente().get(loc).headers["location"] == "/entrar"


def test_one_has_data_it_stays_whichever_side_is_signed_in(web_ctx):
    uid, cl = listo(web_ctx, "datos@x.com")
    vacia = crear_usuario(web_ctx, "vacia@x.com")
    # signed in to the data one, proving the empty one
    r = _confirmar(cl, _prueba(web_ctx, cl, "vacia@x.com"))
    assert r.headers["location"] == "/cuenta/formas?m=unidas"
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, vacia).fusionada_en == uid
    assert _quien(web_ctx, cl) == uid
    # new accounts, now signed in to the EMPTY one proving the data one
    uid2, _ = listo(web_ctx, "datos2@x.com")
    vacia2 = crear_usuario(web_ctx, "vacia2@x.com")
    cl2 = entrar(web_ctx, web_ctx.cliente(), "vacia2@x.com")
    old_cookie = cl2.cookies.get("sesion")
    r = _confirmar(cl2, _prueba(web_ctx, cl2, "datos2@x.com"))
    assert r.headers["location"] == "/cuenta/formas?m=unidas"
    assert cl2.cookies.get("sesion") != old_cookie and _quien(web_ctx, cl2) == uid2   # new session on the account that stays
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, vacia2).fusionada_en == uid2
        assert auth.usuario_de_sesion(db, old_cookie) is None


def test_old_email_signs_into_the_account_that_stays(web_ctx):
    uid, cl = listo(web_ctx, "datos@x.com")
    vacia = crear_usuario(web_ctx, "vacia@x.com")
    _confirmar(cl, _prueba(web_ctx, cl, "vacia@x.com"))
    cl3 = entrar(web_ctx, web_ctx.cliente(), "vacia@x.com")   # code goes to the old email, lands on the stays account
    assert _quien(web_ctx, cl3) == uid
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, vacia).fusionada_en == uid and _quien(web_ctx, cl3) == uid


def test_both_with_data_person_chooses(web_ctx):
    a = _con_datos(web_ctx, "a@x.com", 3)
    b = _con_datos(web_ctx, "b@x.com", 1)
    cl = entrar(web_ctx, web_ctx.cliente(), "b@x.com")
    loc = _prueba(web_ctx, cl, "a@x.com")
    t = cl.get(loc).text
    assert t.count('type="radio"') == 2 and re.search(rf'value="{a}" checked', t)   # default: more activities
    assert _confirmar(cl, loc, queda="999").headers["location"] == "/cuenta/formas?m=no_se_pudo"   # not one of the two
    r = _confirmar(cl, loc, queda=str(b))   # the person insists on the smaller one
    assert r.headers["location"] == "/cuenta/formas?m=unidas"
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, a).fusionada_en == b and db.get(Usuario, b).fusionada_en is None
        assert db.scalar(select(ActividadManual.id).where(ActividadManual.usuario_id == a)) is not None   # data kept, untouched


def test_neither_has_data_older_stays(web_ctx):
    a = crear_usuario(web_ctx, "a@x.com")
    b = crear_usuario(web_ctx, "b@x.com")
    cl = entrar(web_ctx, web_ctx.cliente(), "b@x.com")
    _confirmar(cl, _prueba(web_ctx, cl, "a@x.com"))
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, b).fusionada_en == a


def test_refusals_over_http(web_ctx):
    uid, cl = listo(web_ctx)
    s = crear_usuario(web_ctx, "susp@x.com")
    with web_ctx.sesiones() as db:
        db.get(Usuario, s).suspendido = ahora()
        db.commit()
    r = cl.get(_prueba(web_ctx, cl, "susp@x.com"))
    assert r.status_code == 400 and "suspendida" in r.text
    crear_usuario(web_ctx, "t@x.test")
    assert "prueba" in cl.get(_prueba(web_ctx, cl, "t@x.test")).text
    with web_ctx.sesiones() as db:
        assert db.scalar(select(Fusion.id)) is None


def test_stale_expired_used_and_foreign_proofs(web_ctx):
    uid, cl = listo(web_ctx)
    crear_usuario(web_ctx, "b@x.com")
    loc = _prueba(web_ctx, cl, "b@x.com")
    pid = int(loc.rsplit("/", 1)[1])
    # another person's session
    _, otro = listo(web_ctx, "intruso@x.com")
    assert otro.post(loc, data={"csrf": csrf_de(otro.get("/cuenta/formas").text)}).headers["location"].startswith("/cuenta/formas")
    # the same account in ANOTHER session (proof is bound to the session that asked)
    cl_b = entrar(web_ctx, web_ctx.cliente(), "a@x.com")
    assert cl_b.get(loc).headers["location"] == "/cuenta/formas?m=no_se_pudo"
    # expired
    with web_ctx.sesiones() as db:
        db.get(PruebaCorreo, pid).expira = ahora() - timedelta(seconds=1)
        db.commit()
    assert cl.get(loc).headers["location"] == "/cuenta/formas?m=no_se_pudo"
    # unknown proof, unverified proof
    assert cl.get("/cuenta/unir/9999").headers["location"] == "/cuenta/formas?m=no_se_pudo"
    _pedir(cl, "c2@x.com")
    with web_ctx.sesiones() as db:
        sin = db.scalar(select(PruebaCorreo).where(PruebaCorreo.correo == "c2@x.com"))
    assert cl.get(f"/cuenta/unir/{sin.id}").headers["location"] == "/cuenta/formas?m=no_se_pudo"


def test_used_proof_and_double_post_merge_once(web_ctx):
    uid, cl = listo(web_ctx)
    crear_usuario(web_ctx, "b@x.com")
    loc = _prueba(web_ctx, cl, "b@x.com")
    token = csrf_de(cl.get(loc).text)
    assert cl.post(loc, data={"csrf": token}).headers["location"] == "/cuenta/formas?m=unidas"
    assert cl.post(loc, data={"csrf": token}).headers["location"] == "/cuenta/formas?m=no_se_pudo"   # the proof is spent
    with web_ctx.sesiones() as db:
        assert len(db.scalars(select(Fusion)).all()) == 1


def test_concurrent_merges_cross_nothing(tmp_path):
    """Two threads merge the same pair at once (file SQLite, one connection each): exactly one wins."""
    from web import fusion
    from web.db import crear_motor, crear_sesiones
    from web.modelos import Base
    motor = crear_motor(f"sqlite:///{tmp_path}/c.db")
    Base.metadata.create_all(motor)
    sesiones = crear_sesiones(motor)
    with sesiones() as db:
        q, a = Usuario(correo="q@x.com"), Usuario(correo="a@x.com")
        db.add_all([q, a])
        db.commit()
        qid, aid = q.id, a.id
    res = []

    def hacer(de, en):
        with sesiones() as db:
            try:
                fusion.fusionar(db, db.get(Usuario, de), db.get(Usuario, en), "correo")
                res.append("ok")
            except Exception as e:   # noqa: BLE001 - the loser: FusionError («fusionada») or a locked database
                res.append(type(e).__name__)
    hilos = [threading.Thread(target=hacer, args=(qid, aid)), threading.Thread(target=hacer, args=(aid, qid))]   # even crossed directions
    [h.start() for h in hilos]
    [h.join() for h in hilos]
    assert res.count("ok") == 1
    with sesiones() as db:
        assert len(db.scalars(select(Fusion)).all()) == 1
        assert sum(1 for u in db.scalars(select(Usuario)) if u.fusionada_en is not None) == 1


def test_emails_to_both_and_undo_link_is_one_use(web_ctx):
    uid, cl = listo(web_ctx, "datos@x.com")
    vacia = crear_usuario(web_ctx, "vacia@x.com")
    antes = len(web_ctx.enviados)
    _confirmar(cl, _prueba(web_ctx, cl, "vacia@x.com"))
    union = [e for e in web_ctx.enviados[antes:] if "se unieron" in e[1]]
    assert sorted(e[0] for e in union) == ["datos@x.com", "vacia@x.com"]
    url = re.search(r"https://ahilallevas\.test(/cuenta/deshacer-union/\S+)", union[0][2]).group(1)
    anon = web_ctx.cliente()   # no session needed
    t = anon.get(url).text
    assert "Deshacer la unión" in t
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, vacia).fusionada_en == uid   # GET alone changes nothing
    assert anon.post(url, data={}).status_code == 403
    r = anon.post(url, data={"csrf": csrf_de(t)})
    assert r.status_code == 200 and "separadas" in r.text
    with web_ctx.sesiones() as db:
        v = db.get(Usuario, vacia)
        assert v.fusionada_en is None and v.correo == "vacia@x.com"
        assert db.scalar(select(CorreoCuenta.id).where(CorreoCuenta.usuario_id == uid)) is None
    assert anon.get(url).status_code == 404   # one use
    assert web_ctx.cliente().get("/cuenta/deshacer-union/nope").status_code == 404


def test_google_of_another_account_becomes_a_proof(web_ctx):
    crear_usuario(web_ctx, "g@x.com")
    with web_ctx.sesiones() as db:
        auth.buscar_por_correo(db, "g@x.com").google_sub = "sub-1"
        db.commit()
    uid, cl = listo(web_ctx, "datos@x.com")
    activar(web_ctx)
    r = vuelta(cl, empezar(web_ctx, cl, ligar=1))
    loc = r.headers["location"]
    assert loc.startswith("/cuenta/unir/")
    assert "g@x.com" in cl.get(loc).text
    assert _confirmar(cl, loc).headers["location"] == "/cuenta/formas?m=unidas"
    with web_ctx.sesiones() as db:
        assert db.scalar(select(Usuario.google_sub).where(Usuario.id == uid)) == "sub-1"
        assert db.scalar(select(Fusion.metodo)) == "google"
    # signing in with that Google now reaches the account that stays
    cl2 = web_ctx.cliente()
    vuelta(cl2, empezar(web_ctx, cl2))
    assert _quien(web_ctx, cl2) == uid


def test_deleting_the_account_that_stays_takes_merged_ones_and_download_mentions_merges(web_ctx):
    uid, cl = listo(web_ctx, "datos@x.com")
    vacia = crear_usuario(web_ctx, "vacia@x.com")
    _confirmar(cl, _prueba(web_ctx, cl, "vacia@x.com"))
    import io, json, zipfile
    z = zipfile.ZipFile(io.BytesIO(cl.get("/privacidad/mis-datos/descargar").content))
    assert json.loads(z.read("uniones_de_cuentas.json"))[0]["correo_de_la_otra_cuenta"] == "vacia@x.com"
    r = cl.post("/privacidad/mis-datos/borrar", data={"csrf": csrf_de(cl.get("/privacidad/mis-datos").text), "confirmar": "BORRAR"})
    assert r.status_code == 200
    with web_ctx.sesiones() as db:
        assert db.get(Usuario, uid) is None and db.get(Usuario, vacia) is None and db.scalar(select(Fusion.id)) is None
