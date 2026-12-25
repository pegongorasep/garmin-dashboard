"""W3 (Carga 2): cuántas consultas hace cada petición caliente y la memoria de idioma por sesión (`auth.MemoriaIdioma`)."""
from datetime import date, timedelta

import sqlalchemy as sa

from ayudas import crear_usuario, csrf_de, entrar, post
from web import auth, datos_prueba
from web.modelos import Sesion, Usuario, ahora


def _cuenta_llena(ctx, correo="ana@prueba.test"):
    with ctx.sesiones() as db:
        u = Usuario(correo=correo, nombre="Ana")
        db.add(u)
        db.commit()
        datos_prueba.completar_perfil(db, u, "P")
        datos_prueba.llenar(db, u, "constante", set(datos_prueba.PARTES), date.today(), "P")
        db.commit()
        return u.id, auth.crear_sesion(db, u)


def _contar(ctx, cl, ruta):
    consultas = []
    antes = lambda conn, cur, st, *a: consultas.append(st)   # noqa: E731
    sa.event.listen(ctx.motor, "before_cursor_execute", antes)
    try:
        r = cl.get(ruta)
    finally:
        sa.event.remove(ctx.motor, "before_cursor_execute", antes)
    assert r.status_code == 200
    return len(consultas)


def test_consultas_de_las_peticiones_calientes(web_ctx):
    _, valor = _cuenta_llena(web_ctx, "ana@ejemplo.com")   # Viajes para todos (V7): el data.json hace consultas de más
    cl = web_ctx.cliente()
    cl.cookies.set(auth.COOKIE_SESION, valor)
    for ruta in ("/data.json", "/data.json", "/", "/api/sync"):   # la primera calcula y guarda la caché; el idioma ya queda en memoria
        cl.get(ruta)
    assert _contar(web_ctx, cl, "/data.json") <= 19   # +1: the previous visit, for «Mientras no estabas» (one indexed max); +1: «Saliste de…» (only a person with no group asks); +2: lo ganado mientras no estabas (premios, prendas) y +1 de Tu viaje, las de Viajes (orden, grupos; con viaje en camino son 4) y +1: datos del teléfono (también con tubo)
    assert _contar(web_ctx, cl, "/") <= 5   # +1: ¿hay Entreno? (`data-entreno`)
    assert _contar(web_ctx, cl, "/api/sync") <= 4


# --- memoria de idioma ---

def _idioma(cl):
    return cl.get("/data.json").json()["idioma"]


def _cambiar(cl, idioma):
    r = cl.get("/salir")
    return cl.post("/idioma", data={"csrf": csrf_de(r.text), "idioma": idioma, "siguiente": "/entrar"})


def test_cambio_de_idioma_se_ve_en_la_siguiente_peticion_y_en_otra_sesion(web_ctx):
    uid = crear_usuario(web_ctx, "a@x.com", con_ajustes=True)
    with web_ctx.sesiones() as db:
        otra = auth.crear_sesion(db, db.get(Usuario, uid))
    cl, cl2 = entrar(web_ctx, web_ctx.cliente(), "a@x.com"), web_ctx.cliente()
    cl2.cookies.set(auth.COOKIE_SESION, otra)
    assert _idioma(cl) == _idioma(cl2) == "es"   # las dos sesiones quedan en la memoria
    assert _cambiar(cl, "en").status_code == 303
    cl.cookies.pop("idioma", None)   # sin la cookie de idioma: solo cuenta lo guardado en la cuenta
    assert _idioma(cl) == "en"
    assert _idioma(cl2) == "en"   # la otra sesión de la misma persona también


def test_la_memoria_solo_guarda_idioma_y_nunca_autoriza(web_ctx):
    crear_usuario(web_ctx, "a@x.com", con_ajustes=True)
    cl = entrar(web_ctx, web_ctx.cliente(), "a@x.com")
    assert cl.get("/data.json").status_code == 200
    mem = web_ctx.app.state.memoria_idioma
    assert auth.hash_token(cl.cookies.get(auth.COOKIE_SESION)) in mem._datos   # la clave es el hash, no el token
    assert cl.cookies.get(auth.COOKIE_SESION) not in mem._datos
    with web_ctx.sesiones() as db:   # la sesión desaparece de la base con la memoria caliente
        db.execute(sa.delete(Sesion))
        db.commit()
    assert cl.get("/data.json").status_code == 401


def test_salir_olvida_la_sesion(web_ctx):
    crear_usuario(web_ctx, "a@x.com", con_ajustes=True)
    cl = entrar(web_ctx, web_ctx.cliente(), "a@x.com")
    cl.get("/data.json")
    mem = web_ctx.app.state.memoria_idioma
    assert len(mem._datos) == 1
    assert post(cl, "/salir").status_code == 303
    assert len(mem._datos) == 0


def test_sesion_vencida_o_falsa_no_se_guarda_ni_hereda(web_ctx):
    uid = crear_usuario(web_ctx, "a@x.com", con_ajustes=True)
    with web_ctx.sesiones() as db:
        db.get(Usuario, uid).idioma = "en"
        valor = auth.crear_sesion(db, db.get(Usuario, uid))
        db.get(Sesion, auth.hash_token(valor)).expira = ahora() - timedelta(seconds=1)
        db.commit()
    mem = web_ctx.app.state.memoria_idioma
    for token in (valor, "falso"):
        cl = web_ctx.cliente()
        cl.cookies.set(auth.COOKIE_SESION, token)
        r = cl.get("/data.json", headers={"Accept-Language": "es"})
        assert r.status_code == 401
        assert len(mem._datos) == 0   # un token sin sesión válida no se guarda
        assert "Entra primero" in r.text   # y no heredó el idioma «en» de la cuenta


def test_memoria_vence_a_los_5_minutos_y_se_vacia_al_llenarse():
    t = [0.0]
    mem = auth.MemoriaIdioma(reloj=lambda: t[0])
    mem.guardar("a", 1, "en", mem.version())
    assert mem.leer("a") == (True, "en")
    t[0] = 299
    assert mem.leer("a") == (True, "en")
    t[0] = 300
    assert mem.leer("a") == (False, None)
    for i in range(auth.MemoriaIdioma.TOPE):
        mem.guardar(f"t{i}", i, None, mem.version())
    assert len(mem._datos) == 500
    mem.guardar("uno_mas", 9, "es", mem.version())
    assert len(mem._datos) == 1 and mem.leer("uno_mas") == (True, "es")


def test_olvidar_persona_y_lectura_vieja_no_guarda_lo_viejo():
    mem = auth.MemoriaIdioma()
    v = mem.version()   # una lectura de la base empieza...
    mem.olvidar_persona(1)   # ...y entre tanto cambia el idioma de esa persona
    mem.guardar("a", 1, "es", v)   # su valor viejo ya no entra
    assert mem.leer("a") == (False, None)
    mem.guardar("a", 1, "es", mem.version())
    mem.guardar("b", 1, "es", mem.version())
    mem.guardar("c", 2, "es", mem.version())
    mem.olvidar_persona(1)
    assert mem.leer("a")[0] is False and mem.leer("b")[0] is False and mem.leer("c")[0] is True


def test_borrar_cuenta_olvida_el_idioma(web_ctx):
    crear_usuario(web_ctx, "a@x.com", con_ajustes=True)
    cl = entrar(web_ctx, web_ctx.cliente(), "a@x.com")
    cl.get("/data.json")
    mem = web_ctx.app.state.memoria_idioma
    assert len(mem._datos) == 1
    r = cl.get("/privacidad/mis-datos")
    cl.post("/privacidad/mis-datos/borrar", data={"csrf": csrf_de(r.text), "confirmar": "BORRAR"})
    assert len(mem._datos) == 0


def _miembro(db, gid, i, **kw):
    from web.modelos import MiembroGrupo
    u = Usuario(correo=f"m{i}@prueba.test", nombre=f"M{i}", **kw)
    db.add(u)
    db.commit()
    datos_prueba.completar_perfil(db, u, "P")
    datos_prueba.llenar(db, u, "constante", set(datos_prueba.PARTES), date.today(), "P")
    db.add(MiembroGrupo(grupo_id=gid, usuario_id=u.id))
    db.commit()


def _grupo_con(ctx, n):
    """Ana (con datos) en un grupo con `n` miembros más, todos con datos; devuelve su cookie y el id del grupo."""
    from web.modelos import Grupo, MiembroGrupo
    with ctx.sesiones() as db:
        ana = Usuario(correo="ana@prueba.test", nombre="Ana")
        db.add(ana)
        db.commit()
        datos_prueba.completar_perfil(db, ana, "P")
        datos_prueba.llenar(db, ana, "constante", set(datos_prueba.PARTES), date.today(), "P")
        g = Grupo(nombre="G", creado_por=ana.id)
        db.add(g)
        db.flush()
        db.add(MiembroGrupo(grupo_id=g.id, usuario_id=ana.id, rol="admin"))
        db.commit()
        for i in range(n):
            _miembro(db, g.id, i)
        return auth.crear_sesion(db, ana), g.id


def _consultas_grupo(ctx, cl, gid):
    rutas = (f"/api/grupos/{gid}", "/api/juntos/feed")
    for ruta in rutas:   # la primera vez calcula y guarda la caché de cada miembro
        cl.get(ruta)
    return [_contar(ctx, cl, r) for r in rutas]


def test_grupo_y_feed_cuestan_poco_por_miembro(web_ctx):
    valor, gid = _grupo_con(web_ctx, 2)
    cl = web_ctx.cliente()
    cl.cookies.set(auth.COOKIE_SESION, valor)
    chico = _consultas_grupo(web_ctx, cl, gid)
    with web_ctx.sesiones() as db:
        for i in range(2, 6):
            _miembro(db, gid, i)
    grande = _consultas_grupo(web_ctx, cl, gid)
    for antes, despues in zip(chico, grande):   # 4 miembros más
        assert despues - antes <= 4 * 4, (chico, grande)


def test_feed_no_crece_con_las_publicaciones(web_ctx):
    valor, gid = _grupo_con(web_ctx, 2)
    cl = web_ctx.cliente()
    cl.cookies.set(auth.COOKIE_SESION, valor)
    pocas = _consultas_grupo(web_ctx, cl, gid)
    with web_ctx.sesiones() as db:   # más publicaciones: actividades a mano de todos
        from web.modelos import ActividadManual
        for u in db.scalars(sa.select(Usuario)).all():
            for d in range(1, 15):
                db.add(ActividadManual(usuario_id=u.id, fecha=date.today() - timedelta(days=d), tipo="correr", distancia_m=3000, duracion_s=1200))
        db.commit()
    muchas = _consultas_grupo(web_ctx, cl, gid)
    assert muchas == pocas, (pocas, muchas)
