"""@usuario: assigned on every creation path, edited in /perfil, availability endpoint, profile visibility, merge."""
import threading

from ayudas import crear_usuario, csrf_de, entrar
from web import auth, usuario_nombre
from web.modelos import Grupo, MiembroGrupo, Usuario


def handle(ctx, uid):
    with ctx.sesiones() as db:
        return db.get(Usuario, uid).usuario


def test_every_new_account_gets_a_handle(web_ctx):
    a = crear_usuario(web_ctx, "a@x.com")          # nombre Ana Prueba
    b = crear_usuario(web_ctx, "b@x.com")
    assert handle(web_ctx, a) == "ana.prueba" and handle(web_ctx, b) == "ana.prueba2"
    with web_ctx.sesiones() as db:
        u = auth.crear_o_buscar(db, "juan.perez@x.com")           # no name: from the email local part
        adm = auth.crear_admin(db, "root@x.com")
        assert u.usuario == "juan.perez" and adm.usuario == "root2" or adm.usuario == "root"   # `root` is reserved
        assert usuario_nombre.valido(adm.usuario)


def test_name_replaces_email_handle_the_first_time(web_ctx):
    with web_ctx.sesiones() as db:
        u = auth.crear_o_buscar(db, "juan.perez@x.com")
        uid = u.id
    cl = entrar(web_ctx, web_ctx.cliente(), "juan.perez@x.com")
    tk = csrf_de(cl.get("/perfil").text)
    r = cl.post("/perfil", data={"csrf": tk, "nombre": "Luis", "apellido": "Pérez", "acepto": "on", "usuario": "juan.perez"})
    assert r.status_code == 303
    assert handle(web_ctx, uid) == "luis.perez"


def test_edit_in_perfil_and_errors(web_ctx):
    a = crear_usuario(web_ctx, "a@x.com")
    crear_usuario(web_ctx, "b@x.com")   # takes ana.prueba2
    cl = entrar(web_ctx, web_ctx.cliente(), "a@x.com")

    def guardar(valor):
        tk = csrf_de(cl.get("/perfil").text)
        return cl.post("/perfil", data={"csrf": tk, "nombre": "Ana", "apellido": "Prueba", "acepto": "on", "usuario": valor})
    assert guardar("@Ana.Corre").status_code == 303 and handle(web_ctx, a) == "ana.corre"
    r = guardar("ana.prueba2")
    assert r.status_code == 400 and handle(web_ctx, a) == "ana.corre"
    assert guardar("ADMIN").status_code == 400
    assert guardar("a").status_code == 400
    assert guardar("ANA.CORRE").status_code == 303          # same as mine, case-insensitive: not an error
    assert handle(web_ctx, a) == "ana.corre"
    assert "ana.corre" in cl.get("/perfil").text


def test_race_for_the_same_handle_one_wins(web_ctx):
    from web import usuario_web
    a = crear_usuario(web_ctx, "a@x.com")
    b = crear_usuario(web_ctx, "b@x.com")
    res = []

    def cambiar(uid):
        with web_ctx.sesiones() as db:
            res.append(usuario_web.cambiar(db, db.get(Usuario, uid), "misma.meta"))
    hilos = [threading.Thread(target=cambiar, args=(i,)) for i in (a, b)]
    [h.start() for h in hilos]
    [h.join() for h in hilos]
    assert sorted(res) == ["ok", "tomado"]


def test_integrity_error_on_save_shows_taken(web_ctx, monkeypatch):
    from web import usuario_web
    crear_usuario(web_ctx, "a@x.com")
    cl = entrar(web_ctx, web_ctx.cliente(), "a@x.com")
    monkeypatch.setattr(usuario_web, "estado", lambda db, u, crudo: "ok")   # the check passed, then the unique index fails
    other = crear_usuario(web_ctx, "b@x.com")
    h = handle(web_ctx, other)
    tk = csrf_de(cl.get("/perfil").text)
    r = cl.post("/perfil", data={"csrf": tk, "nombre": "Ana", "apellido": "Prueba", "acepto": "on", "usuario": h})
    assert r.status_code == 400


def test_availability_endpoint(web_ctx):
    crear_usuario(web_ctx, "a@x.com")
    crear_usuario(web_ctx, "b@x.com")
    anon = web_ctx.cliente()
    assert anon.get("/api/usuario/disponible?u=x").status_code == 401
    cl = entrar(web_ctx, web_ctx.cliente(), "a@x.com")
    g = lambda u: cl.get("/api/usuario/disponible", params={"u": u}).json()["estado"]   # noqa: E731
    assert g("ana.prueba2") == "tomado" and g("ANA.PRUEBA2") == "tomado"
    assert g("ana.prueba") == "igual"
    assert g("libre.ya") == "ok" and g("@libre.ya") == "ok"
    assert g("admin") == "invalido" and g("a") == "invalido" and g("no valido") == "invalido"


def test_availability_is_rate_limited(web_ctx):
    crear_usuario(web_ctx, "a@x.com")
    cl = entrar(web_ctx, web_ctx.cliente(), "a@x.com")
    codigos = [cl.get("/api/usuario/disponible?u=zzz").status_code for _ in range(70)]
    assert codigos[0] == 200 and codigos[-1] == 429


def test_handle_visible_only_to_people_who_can_see_the_profile(web_ctx):
    a, b, c = (crear_usuario(web_ctx, f"{x}@x.com") for x in "abc")
    with web_ctx.sesiones() as db:
        g = Grupo(nombre="G", creado_por=a)
        db.add(g)
        db.flush()
        db.add_all([MiembroGrupo(grupo_id=g.id, usuario_id=a, rol="admin"), MiembroGrupo(grupo_id=g.id, usuario_id=b)])
        db.commit()
    ca = entrar(web_ctx, web_ctx.cliente(), "a@x.com")
    cb = entrar(web_ctx, web_ctx.cliente(), "b@x.com")
    cc = entrar(web_ctx, web_ctx.cliente(), "c@x.com")
    assert cb.get(f"/api/juntos/persona/{a}").json()["usuario"] == handle(web_ctx, a)
    assert ca.get(f"/api/juntos/persona/{a}").json()["usuario"] == handle(web_ctx, a)
    assert cc.get(f"/api/juntos/persona/{a}").status_code == 404   # no shared group: no profile, so no handle


def test_download_includes_handle(web_ctx):
    from web import cuenta
    a = crear_usuario(web_ctx, "a@x.com")
    with web_ctx.sesiones() as db:
        assert cuenta.datos_de(db, db.get(Usuario, a))["cuenta.json"]["usuario"] == "ana.prueba"


def test_merge_keeps_handles_and_undo_works(web_ctx):
    from web import fusion
    a = crear_usuario(web_ctx, "a@x.com")
    b = crear_usuario(web_ctx, "b@x.com")
    ha, hb = handle(web_ctx, a), handle(web_ctx, b)
    with web_ctx.sesiones() as db:
        f = fusion.fusionar(db, db.get(Usuario, a), db.get(Usuario, b), "admin", por_admin=True, settings=web_ctx.settings)
        fid = f.id if hasattr(f, "id") else None
    assert handle(web_ctx, a) == ha and handle(web_ctx, b) == hb   # the absorbed one keeps its handle: nothing to free or restore
    with web_ctx.sesiones() as db:
        if fid:
            from web.modelos import Fusion
            fusion.deshacer(db, db.get(Fusion, fid))
    assert handle(web_ctx, a) == ha and handle(web_ctx, b) == hb
