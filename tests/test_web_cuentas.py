from datetime import timedelta

from web import auth
from web.modelos import CodigoLogin, Coach, LigaLogin, Sesion, Usuario, ahora
from ayudas import codigo_de, con_codigo, crear_usuario, csrf_de, entrar, post


def liga_nueva(ctx, correo) -> str:
    """Liga vieja (ya no se manda por correo): la crea directo para probar que sigue sirviendo."""
    with ctx.sesiones() as db:
        return "/entrar/liga/" + auth.crear_liga(db, auth.buscar_por_correo(db, correo))


def soy_nuevo(cl, r):
    """The code was right for an address with no account: answer «Sí, soy nuevo» (web/registro_nuevo.py)."""
    assert r.status_code == 303 and r.headers["location"].startswith("/cuenta/nueva/")
    return cl.post(r.headers["location"] + "/crear", data={"csrf": csrf_de(cl.get(r.headers["location"]).text)})


def test_invitacion_de_un_solo_uso(web_ctx):
    with web_ctx.sesiones() as db:
        token = auth.crear_invitacion(db, None, "Adrián")
        # en la base solo queda el hash
        assert token not in str(db.execute(auth.select(auth.Invitacion.token_hash)).scalars().all())
    cl = web_ctx.cliente()
    assert "Adrián" in cl.get(f"/invitacion/{token}").text
    r = post(cl, f"/invitacion/{token}", correo="Nuevo@Ejemplo.com")
    assert auth.MENSAJE_LIGA in r.text
    assert len(web_ctx.enviados) == 1 and web_ctx.enviados[0][0] == "nuevo@ejemplo.com"
    assert soy_nuevo(cl, con_codigo(cl, "nuevo@ejemplo.com", codigo_de(web_ctx))).status_code == 303   # spent after «Sí, soy nuevo»
    # segunda vez: ya no sirve
    assert "ya se usó" in web_ctx.cliente().get(f"/invitacion/{token}").text
    otro = web_ctx.cliente()
    r = otro.post(f"/invitacion/{token}", data={"csrf": csrf_de(otro.get("/entrar").text), "correo": "otro@ejemplo.com"})
    assert r.status_code == 400
    with web_ctx.sesiones() as db:
        assert auth.buscar_por_correo(db, "otro@ejemplo.com") is None


def test_invitacion_vencida(web_ctx):
    with web_ctx.sesiones() as db:
        token = auth.crear_invitacion(db, None)
        inv = db.get(auth.Invitacion, auth.hash_token(token))
        inv.expira = ahora() - timedelta(seconds=1)
        db.commit()
    assert "ya se usó o venció" in web_ctx.cliente().get(f"/invitacion/{token}").text


def test_invitacion_con_correo_existente_no_se_gasta_ni_revela(web_ctx):
    crear_usuario(web_ctx, "ya@x.com")
    with web_ctx.sesiones() as db:
        token = auth.crear_invitacion(db, None)
    r = post(web_ctx.cliente(), f"/invitacion/{token}", correo="ya@x.com")
    assert auth.MENSAJE_LIGA in r.text and len(web_ctx.enviados) == 1
    with web_ctx.sesiones() as db:
        assert auth.invitacion_vigente(db, token) is not None


def test_login_misma_respuesta_exista_o_no(web_ctx):
    crear_usuario(web_ctx, "si@x.com")
    cl = web_ctx.cliente()
    a = post(cl, "/entrar", correo="si@x.com")
    b = post(cl, "/entrar", correo="no@x.com")
    assert auth.MENSAJE_LIGA in a.text and auth.MENSAJE_LIGA in b.text
    assert [e[0] for e in web_ctx.enviados] == ["si@x.com", "no@x.com"]   # registro abierto: el correo nuevo crea su cuenta


def test_correo_nuevo_crea_cuenta_y_entra(web_ctx):
    cl = web_ctx.cliente()
    post(cl, "/entrar", correo="Nuevo@Ejemplo.com")
    with web_ctx.sesiones() as db:
        assert auth.buscar_por_correo(db, "nuevo@ejemplo.com") is None   # nothing is created before «¿Es tu primera vez?»
    r = cl.post("/entrar/codigo", data={"csrf": csrf_de(cl.get("/entrar").text), "correo": "nuevo@ejemplo.com", "codigo": codigo_de(web_ctx)})
    assert r.status_code == 303 and r.headers["location"].startswith("/cuenta/nueva/")
    r = cl.post(r.headers["location"] + "/crear", data={"csrf": csrf_de(cl.get(r.headers["location"]).text)})
    assert r.status_code == 303 and auth.COOKIE_SESION in r.headers["set-cookie"]
    with web_ctx.sesiones() as db:
        assert auth.buscar_por_correo(db, "nuevo@ejemplo.com") is not None


def test_correo_invalido_no_crea_ni_manda(web_ctx):
    r = post(web_ctx.cliente(), "/entrar", correo="no-es-correo")
    assert auth.MENSAJE_LIGA in r.text and not web_ctx.enviados


def test_limite_de_codigos_por_ip(web_ctx):
    cl = web_ctx.cliente()
    for i in range(25):
        r = post(cl, "/entrar", correo=f"p{i}@x.com")
        assert auth.MENSAJE_LIGA in r.text   # misma respuesta pasado el límite
    assert len(web_ctx.enviados) == 20
    otra = web_ctx.cliente()
    otra.headers["x-forwarded-for"] = "9.9.9.9"
    post(otra, "/entrar", correo="otra@x.com")
    assert len(web_ctx.enviados) == 21


def test_limite_por_ip_con_hilos():
    import threading
    lim = auth.LimitePorIp(tope=20, ventana=3600)
    res = []
    hilos = [threading.Thread(target=lambda: res.append(lim.permite("1.1.1.1"))) for _ in range(60)]
    [h.start() for h in hilos]
    [h.join() for h in hilos]
    assert sum(res) == 20


def test_limite_de_cinco_ligas_por_hora(web_ctx):
    crear_usuario(web_ctx, "si@x.com")
    cl = web_ctx.cliente()
    for _ in range(7):
        post(cl, "/entrar", correo="si@x.com")
    assert len(web_ctx.enviados) == 5


def test_liga_un_uso_y_sesion(web_ctx):
    crear_usuario(web_ctx, "si@x.com", con_ajustes=False)
    cl = web_ctx.cliente()
    url = liga_nueva(web_ctx, "si@x.com")
    # abrir la liga (un escáner de correo) no la gasta
    page = cl.get(url)
    assert "Entrar a Ahí la Llevas" in page.text and cl.get(url).status_code == 200
    r = cl.post(url, data={"csrf": csrf_de(page.text)})
    assert r.status_code == 303 and r.headers["location"] == "/"
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=lax" in cookie
    r = cl.get("/")   # sin aviso aceptado: a /perfil (E1)
    assert r.status_code == 303 and r.headers["location"] == "/perfil"
    # la liga ya no vale
    assert "ya se usó o venció" in web_ctx.cliente().get(url).text
    assert cl.post(url, data={"csrf": csrf_de(cl.get("/salir").text)}).status_code == 400


def test_liga_vencida(web_ctx):
    crear_usuario(web_ctx, "si@x.com")
    url = liga_nueva(web_ctx, "si@x.com")
    with web_ctx.sesiones() as db:
        for liga in db.query(LigaLogin):
            liga.expira = ahora() - timedelta(minutes=1)
        db.commit()
    assert "ya se usó o venció" in web_ctx.cliente().get(url).text


def test_salir_borra_la_sesion(web_ctx):
    crear_usuario(web_ctx, "si@x.com")
    cl = entrar(web_ctx, web_ctx.cliente(), "si@x.com")
    assert cl.get("/data.json").status_code == 200   # sesión válida (sin ajustes: config de fábrica)
    r = post(cl, "/salir")
    assert r.status_code == 303
    with web_ctx.sesiones() as db:
        assert db.query(Sesion).count() == 0
    assert cl.get("/data.json").status_code == 401


def test_sesion_vence_a_los_60_dias_y_se_renueva(web_ctx):
    uid = crear_usuario(web_ctx, "si@x.com")
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        valor = auth.crear_sesion(db, u)
        s = db.get(Sesion, auth.hash_token(valor))
        s.ultima_vez, s.expira = ahora() - timedelta(hours=2), ahora() + timedelta(days=1)
        db.commit()
        assert auth.usuario_de_sesion(db, valor).id == uid
        assert db.get(Sesion, auth.hash_token(valor)).expira > ahora() + timedelta(days=59)
        s.expira = ahora() - timedelta(seconds=1)
        db.commit()
        assert auth.usuario_de_sesion(db, valor) is None


def test_post_sin_csrf_o_con_csrf_falso_da_403(web_ctx):
    crear_usuario(web_ctx, "si@x.com")
    cl = web_ctx.cliente()
    assert cl.post("/entrar", data={"correo": "si@x.com"}).status_code == 403
    cl.get("/entrar")
    assert cl.post("/entrar", data={"correo": "si@x.com", "csrf": "falso"}).status_code == 403
    # el token de otra cookie tampoco sirve
    otro = web_ctx.cliente()
    token_ajeno = csrf_de(otro.get("/entrar").text)
    assert cl.post("/entrar", data={"correo": "si@x.com", "csrf": token_ajeno}).status_code == 403
    assert web_ctx.enviados == []
    assert web_ctx.cliente().post("/salir", data={}).status_code == 403


def test_nadie_ve_el_data_json_de_otro(web_ctx):
    a = crear_usuario(web_ctx, "a@x.com", con_ajustes=True)
    b = crear_usuario(web_ctx, "b@x.com", con_ajustes=True)
    cl = entrar(web_ctx, web_ctx.cliente(), "a@x.com")
    assert cl.get(f"/a/{b}/data.json").status_code == 404
    assert cl.get("/a/9999/data.json").status_code == 404
    # con acceso de coach sí (ver F5), y quitarlo lo corta
    with web_ctx.sesiones() as db:
        db.add(Coach(atleta_id=b, coach_id=a))
        db.commit()
    assert cl.get(f"/a/{b}/data.json").status_code != 404
    with web_ctx.sesiones() as db:
        db.query(Coach).delete()
        db.commit()
    assert cl.get(f"/a/{b}/data.json").status_code == 404


def test_permisos_puede_ver_y_editar(web_ctx):
    from web.permisos import puede_editar, puede_ver
    a = crear_usuario(web_ctx, "a@x.com")
    b = crear_usuario(web_ctx, "b@x.com")
    with web_ctx.sesiones() as db:
        ua = db.get(Usuario, a)
        assert puede_ver(db, ua, a) and puede_editar(db, ua, a)
        assert not puede_ver(db, ua, b) and not puede_editar(db, ua, b) and not puede_ver(db, None, a)
        ua.es_admin = True   # el admin no ve a los demás
        assert not puede_ver(db, ua, b)


def test_sin_sesion_no_hay_data_y_el_sitio_no_sirve_data_json_del_disco(web_ctx):
    cl = web_ctx.cliente()
    assert cl.get("/data.json").status_code == 401
    assert 'href="/entrar"' in cl.get("/").text
    for nombre in ("app.js", "vistas.js", "charts.js", "iconos.js", "styles.css", "tokens.css", "fuentes/Lexend-latin.woff2"):
        assert cl.get("/" + nombre).status_code == 200
    for nombre in ("index.html", "../config.yaml", "plan.json", ".env"):
        assert cl.get("/" + nombre).status_code == 404
    assert cl.get("/salud").json() == {"ok": True}


def test_cabeceras_de_seguridad(web_ctx):
    r = web_ctx.cliente().get("/")
    assert r.headers["x-frame-options"] == "DENY" and "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-store"


def test_hsts_solo_con_https(web_ctx):
    from fastapi.testclient import TestClient
    r = web_ctx.cliente().get("/")
    assert r.headers["strict-transport-security"] == "max-age=31536000; includeSubDomains"
    http = TestClient(web_ctx.app, base_url="http://localhost")
    assert "strict-transport-security" not in http.get("/").headers
    proxy = http.get("/", headers={"x-forwarded-proto": "https"})
    assert "strict-transport-security" in proxy.headers


def test_codigo_correcto_crea_sesion_y_solo_sirve_una_vez(web_ctx):
    crear_usuario(web_ctx, "si@x.com")
    cl = web_ctx.cliente()
    r = post(cl, "/entrar", correo="si@x.com")
    assert "name=\"codigo\"" in r.text and "/entrar/liga/" not in web_ctx.enviados[-1][2]
    cod = codigo_de(web_ctx)
    with web_ctx.sesiones() as db:   # solo queda el hash
        assert cod not in db.query(CodigoLogin).one().codigo_hash
    r = con_codigo(cl, "SI@x.com", cod)
    assert r.status_code == 303 and "httponly" in r.headers["set-cookie"].lower()
    assert cl.get("/").headers["location"] == "/perfil"
    assert con_codigo(web_ctx.cliente(), "si@x.com", cod).status_code == 400


def test_codigo_equivocado_cinco_veces_bloquea(web_ctx):
    crear_usuario(web_ctx, "si@x.com")
    cl = web_ctx.cliente()
    post(cl, "/entrar", correo="si@x.com")
    cod = codigo_de(web_ctx)
    mal = "000000" if cod != "000000" else "111111"
    for _ in range(5):
        assert con_codigo(cl, "si@x.com", mal).status_code == 400
    r = con_codigo(cl, "si@x.com", cod)   # ya con el bueno: bloqueado
    assert r.status_code == 400 and "Código incorrecto o vencido" in r.text


def test_codigo_vencido_falla(web_ctx):
    crear_usuario(web_ctx, "si@x.com")
    cl = web_ctx.cliente()
    post(cl, "/entrar", correo="si@x.com")
    with web_ctx.sesiones() as db:
        for c in db.query(CodigoLogin):
            c.expira = ahora() - timedelta(minutes=1)
        db.commit()
    assert con_codigo(cl, "si@x.com", codigo_de(web_ctx)).status_code == 400


def test_codigo_de_correo_inexistente_no_revela_nada(web_ctx):
    cl = web_ctx.cliente()
    assert con_codigo(cl, "no@x.com", "123456").status_code == 400
    assert not web_ctx.enviados


def test_invitacion_mas_codigo_crea_la_cuenta(web_ctx):
    with web_ctx.sesiones() as db:
        token = auth.crear_invitacion(db, None)
    cl = web_ctx.cliente()
    post(cl, f"/invitacion/{token}", correo="nuevo@x.com")
    r = soy_nuevo(cl, con_codigo(cl, "nuevo@x.com", codigo_de(web_ctx)))
    assert r.status_code == 303
    with web_ctx.sesiones() as db:
        assert auth.buscar_por_correo(db, "nuevo@x.com") is not None


def test_codigo_con_plan_lleva_a_instalar_y_siguiente_malo_va_a_inicio(web_ctx):
    crear_usuario(web_ctx, "si@x.com", con_ajustes=True)
    cl = web_ctx.cliente()
    post(cl, "/entrar", correo="si@x.com")
    r = con_codigo(cl, "si@x.com", codigo_de(web_ctx))
    assert r.headers["location"] == "/instalar?siguiente=/"
    ok = cl.get("/instalar?siguiente=/plan")
    assert ok.status_code == 200 and 'href="/plan"' in ok.text and "Compartir" in ok.text
    assert 'id="inst-toca-android" hidden' in ok.text   # «Toca el botón» solo sale si llegó beforeinstallprompt
    assert 'id="inst-otro" hidden' in ok.text and "package=com.android.chrome" in ok.text   # DuckDuckGo y otros: «Ábrela en Chrome»
    for malo in ("//evil.com", "https://evil.com", "/\\evil.com", "evil"):
        assert 'href="/"' in cl.get("/instalar", params={"siguiente": malo}).text


def test_doble_envio_del_codigo_con_sesion_redirige(web_ctx):
    crear_usuario(web_ctx, "dob@x.com")
    cl = web_ctx.cliente()
    post(cl, "/entrar", correo="dob@x.com")
    codigo = codigo_de(web_ctx)
    assert con_codigo(cl, "dob@x.com", codigo).status_code == 303

    def otra_vez(c, correo):
        return c.post("/entrar/codigo", data={"csrf": csrf_de(c.get("/entrar/liga/x").text), "correo": correo, "codigo": codigo})
    # el segundo envío del mismo código: ya hay sesión de esa cuenta
    r = otra_vez(cl, "Dob@x.com")
    assert r.status_code == 303 and "sesion=" not in r.headers.get("set-cookie", "")
    # otro correo con esa sesión, o sin sesión: 400
    assert otra_vez(cl, "otro@x.com").status_code == 400
    assert con_codigo(web_ctx.cliente(), "dob@x.com", codigo).status_code == 400
    # sin CSRF: 403
    assert cl.post("/entrar/codigo", data={"correo": "dob@x.com", "codigo": codigo}).status_code == 403


def test_doble_envio_de_la_invitacion(web_ctx):
    with web_ctx.sesiones() as db:
        token = auth.crear_invitacion(db, None)
    cl = web_ctx.cliente()
    post(cl, f"/invitacion/{token}", correo="nuevo2@x.com")
    soy_nuevo(cl, con_codigo(cl, "nuevo2@x.com", codigo_de(web_ctx)))
    # con sesión de esa cuenta: GET y POST de la invitación ya usada van a /
    assert cl.get(f"/invitacion/{token}").status_code == 303
    r = cl.post(f"/invitacion/{token}", data={"csrf": csrf_de(cl.get("/entrar/liga/x").text), "correo": "nuevo2@x.com"})
    assert r.status_code == 303 and r.headers["location"] == "/"
    # otro correo con esa sesión: 400
    r = cl.post(f"/invitacion/{token}", data={"csrf": csrf_de(cl.get("/entrar/liga/x").text), "correo": "otro2@x.com"})
    assert r.status_code == 400
    # otra persona con sesión: GET como hoy
    crear_usuario(web_ctx, "ajeno@x.com")
    o = entrar(web_ctx, web_ctx.cliente(), "ajeno@x.com")
    assert o.get(f"/invitacion/{token}").status_code == 200


def test_formularios_de_entrada_llevan_un_envio(web_ctx):
    cl = web_ctx.cliente()
    t = cl.get("/entrar").text
    assert "data-un-envio" in t and "/estaticos/un_envio.js" in t
    assert cl.get("/estaticos/un_envio.js").status_code == 200
    assert t.count("/estaticos/un_envio.js") == 1 and 'data-offline="Sin conexión a internet' in t   # one include, from base.html (every page with forms)


def test_liga_sin_limite_para_ligas_de_prueba_del_admin(web_ctx):
    crear_usuario(web_ctx, "adm@x.com")
    with web_ctx.sesiones() as db:
        u = auth.buscar_por_correo(db, "adm@x.com")
        for _ in range(auth.LIGAS_POR_HORA):
            assert auth.crear_liga(db, u) is not None
        assert auth.crear_liga(db, u) is None
        assert auth.crear_liga(db, u, limitar=False) is not None


def test_es_miembro_niega_sin_sesion_borrado_y_ajeno(web_ctx):
    from web import permisos
    from web.modelos import Grupo, MiembroGrupo
    crear_usuario(web_ctx, "m@x.com")
    crear_usuario(web_ctx, "n@x.com")
    with web_ctx.sesiones() as db:
        m, n = auth.buscar_por_correo(db, "m@x.com"), auth.buscar_por_correo(db, "n@x.com")
        g = Grupo(nombre="G", creado_por=m.id)
        db.add(g)
        db.flush()
        db.add(MiembroGrupo(grupo_id=g.id, usuario_id=m.id, rol="admin"))
        db.flush()
        assert permisos.es_miembro(db, m, g.id)
        assert not permisos.es_miembro(db, n, g.id)
        assert not permisos.es_miembro(db, None, g.id)
        m.borrado = ahora()
        assert not permisos.es_miembro(db, m, g.id)
