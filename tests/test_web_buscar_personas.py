"""GET /api/personas/buscar: match rules, exclusions, ordering, privacy, rate limit."""
from sqlalchemy import select

from ayudas import entrar
from web.modelos import Bloqueo, FotoPerfil, Grupo, MiembroGrupo, Usuario, ahora


def hacer(ctx, correo, nombre, apellido, usuario=None, **campos):
    with ctx.sesiones() as db:
        u = Usuario(correo=correo, nombre=nombre, apellido=apellido, verificado=ahora(), usuario=usuario, **campos)
        db.add(u)
        db.commit()
        return u.id


def grupo(ctx, *ids):
    with ctx.sesiones() as db:
        g = Grupo(nombre="G", creado_por=ids[0])
        db.add(g)
        db.flush()
        db.add_all([MiembroGrupo(grupo_id=g.id, usuario_id=i, rol="admin" if k == 0 else "miembro") for k, i in enumerate(ids)])
        db.commit()
        return g.id


def buscar(cl, q, **extra):
    r = cl.get("/api/personas/buscar", params={"q": q, **extra})
    assert r.status_code == 200, r.text
    return r.json()["personas"]


def yo(ctx, correo="yo@x.com", nombre="Yo", apellido="Mismo", usuario="yo.mismo"):
    hacer(ctx, correo, nombre, apellido, usuario)
    return entrar(ctx, ctx.cliente(), correo)


def test_requires_session_and_three_chars(web_ctx):
    assert web_ctx.cliente().get("/api/personas/buscar?q=ab").status_code == 401
    cl = yo(web_ctx)
    hacer(web_ctx, "a@x.com", "Ana", "Lopez", "ana.lopez")
    assert buscar(cl, "a") == [] and buscar(cl, "@a") == [] and buscar(cl, "") == []
    assert buscar(cl, "an") == [] and buscar(cl, "a.n") == []   # 2 chars rejected
    assert [p["usuario"] for p in buscar(cl, "ana")] == ["ana.lopez"]


def test_matches_username_prefix_and_name_words_without_accents(web_ctx):
    cl = yo(web_ctx)
    hacer(web_ctx, "g@x.com", "José", "Gómez Núñez", "jose.gomez")
    hacer(web_ctx, "o@x.com", "Otra", "Persona", "otra.persona")
    assert [p["usuario"] for p in buscar(cl, "@jose.go")] == ["jose.gomez"]
    assert [p["usuario"] for p in buscar(cl, "GOMEZ")] == ["jose.gomez"]            # last name, accents/case folded
    assert [p["usuario"] for p in buscar(cl, "jose nun")] == ["jose.gomez"]        # every typed word starts a name word
    assert [p["usuario"] for p in buscar(cl, "nunez gom")] == ["jose.gomez"]
    assert buscar(cl, "otro") == []
    assert buscar(cl, "pedro") == []


def test_result_has_only_the_allowed_fields_never_email(web_ctx):
    cl = yo(web_ctx)
    hacer(web_ctx, "secreto@x.com", "Ana", "Lopez", "ana.lopez")
    r = cl.get("/api/personas/buscar", params={"q": "ana"})
    assert "secreto" not in r.text and "@x.com" not in r.text
    assert set(r.json()["personas"][0]) == {"id", "usuario", "nombre", "apellido", "foto"}
    assert buscar(cl, "secreto@x.com") == [] and buscar(cl, "secreto") == []     # never searched by email


def test_not_findable_by_name_only_exact_username(web_ctx):
    cl = yo(web_ctx)
    hacer(web_ctx, "p@x.com", "Privada", "Perez", "priv.perez", buscable_por_nombre=False)
    assert buscar(cl, "privada") == [] and buscar(cl, "perez") == [] and buscar(cl, "priv") == [] and buscar(cl, "priv.pere") == []
    assert [p["usuario"] for p in buscar(cl, "priv.perez")] == ["priv.perez"]
    assert [p["usuario"] for p in buscar(cl, "@PRIV.PEREZ")] == ["priv.perez"]


def test_exclusions(web_ctx):
    cl = yo(web_ctx, usuario="ana.yo", nombre="Ana", apellido="Yo")
    ids = {k: hacer(web_ctx, f"{k}@x.com", "Ana", k.capitalize(), f"ana.{k}") for k in ("ok", "bloqueada", "bloqueadora", "borrada", "unida", "suspendida")}
    hacer(web_ctx, "sin@x.com", None, None, "ana.sinnombre")
    hacer(web_ctx, "d@demo.test", "Ana", "Demo", "ana.demo")
    with web_ctx.sesiones() as db:
        yo_id = db.scalar(select(Usuario.id).where(Usuario.correo == "yo@x.com"))
        db.add_all([Bloqueo(bloqueador_id=yo_id, bloqueado_id=ids["bloqueada"]), Bloqueo(bloqueador_id=ids["bloqueadora"], bloqueado_id=yo_id)])
        db.get(Usuario, ids["borrada"]).borrado = ahora()
        db.get(Usuario, ids["unida"]).fusionada_en = ids["ok"]
        db.get(Usuario, ids["suspendida"]).suspendido = ahora()
        db.commit()
    assert [p["usuario"] for p in buscar(cl, "ana")] == ["ana.ok"]                  # not me, not blocked either way, not deleted/merged/suspended/unnamed/demo


def test_demo_world_is_sealed_both_ways(web_ctx):
    hacer(web_ctx, "real@x.com", "Ana", "Real", "ana.real")
    hacer(web_ctx, "d@demo.test", "Ana", "Demo", "ana.demo")
    real = yo(web_ctx)
    demo = yo(web_ctx, "yo@demo.test", "Yo", "Demo", "yo.demo")
    assert [p["usuario"] for p in buscar(real, "ana")] == ["ana.real"]
    assert [p["usuario"] for p in buscar(demo, "ana")] == ["ana.demo"]


def test_order_shared_group_then_exact_then_rest(web_ctx):
    cl = yo(web_ctx)
    mi = hacer(web_ctx, "m@x.com", "Zeta", "Compañera", "zeta.comp")
    exacta = hacer(web_ctx, "e@x.com", "Otra", "Cosa", "zeta")
    hacer(web_ctx, "r@x.com", "Zeta", "Alfa", "zeta.alfa")
    with web_ctx.sesiones() as db:
        yo_id = db.scalar(select(Usuario.id).where(Usuario.correo == "yo@x.com"))
    grupo(web_ctx, yo_id, mi)
    assert [p["usuario"] for p in buscar(cl, "zeta")] == ["zeta.comp", "zeta", "zeta.alfa"]
    assert exacta


def test_max_ten(web_ctx):
    cl = yo(web_ctx)
    for i in range(15):
        hacer(web_ctx, f"n{i}@x.com", "Nino", f"N{i}", f"nino.{i:02d}")
    assert len(buscar(cl, "nino")) == 10


def test_group_param_marks_members_only_for_members_of_that_group(web_ctx):
    cl = yo(web_ctx)
    otra = hacer(web_ctx, "o@x.com", "Ana", "Otra", "ana.otra")
    libre = hacer(web_ctx, "l@x.com", "Ana", "Libre", "ana.libre")
    with web_ctx.sesiones() as db:
        yo_id = db.scalar(select(Usuario.id).where(Usuario.correo == "yo@x.com"))
    gid = grupo(web_ctx, yo_id, otra)
    r = {p["usuario"]: p for p in buscar(cl, "ana", grupo_id=gid)}
    assert r["ana.otra"]["miembro"] is True and r["ana.libre"]["miembro"] is False
    ajeno = grupo(web_ctx, libre)
    assert all(p["miembro"] is False for p in buscar(cl, "ana", grupo_id=ajeno))     # not my group: no membership leak
    assert libre


def test_photo_url_only_for_people_sharing_a_group(web_ctx):
    cl = yo(web_ctx)
    comun = hacer(web_ctx, "c@x.com", "Ana", "Comun", "ana.comun")
    lejos = hacer(web_ctx, "l@x.com", "Ana", "Lejos", "ana.lejos")
    with web_ctx.sesiones() as db:
        yo_id = db.scalar(select(Usuario.id).where(Usuario.correo == "yo@x.com"))
        db.add_all([FotoPerfil(usuario_id=comun, contenido=b"x"), FotoPerfil(usuario_id=lejos, contenido=b"x")])
        db.commit()
    grupo(web_ctx, yo_id, comun)
    r = {p["usuario"]: p["foto"] for p in buscar(cl, "ana")}
    assert r["ana.comun"] == f"/perfil/foto/{comun}" and r["ana.lejos"] is None


def test_rate_limit(web_ctx):
    cl = yo(web_ctx)
    codigos = [cl.get("/api/personas/buscar?q=zz").status_code for _ in range(35)]
    assert codigos[:30] == [200] * 30 and codigos[-1] == 429


def test_toggle_in_ajustes_saves(web_ctx):
    from ayudas import csrf_de
    cl = yo(web_ctx)
    html = cl.get("/ajustes").text
    assert "buscable_por_nombre" in html
    tk = csrf_de(html)
    cl.post("/ajustes/compartir", data={"csrf": tk, "compartir_actividades": "1", "compartir_plan": "1"})
    with web_ctx.sesiones() as db:
        assert db.scalar(select(Usuario.buscable_por_nombre).where(Usuario.correo == "yo@x.com")) is False
    cl.post("/ajustes/compartir", data={"csrf": tk, "buscable_por_nombre": "1"})
    with web_ctx.sesiones() as db:
        assert db.scalar(select(Usuario.buscable_por_nombre).where(Usuario.correo == "yo@x.com")) is True


def test_separators_substring_and_one_typo(web_ctx):
    cl = yo(web_ctx)
    hacer(web_ctx, "l@x.com", "Leandro", "Peniche", "leandro.peniche")
    for q in ("leandropeniche", "leandro peniche", "leandro_peniche", "andro.pen", "peniche", "leandropenichea", "leandropeniche", "leandroo", "leanrdopeniche"):
        assert [p["usuario"] for p in buscar(cl, q)] == ["leandro.peniche"], q
    assert buscar(cl, "leax") == [] and buscar(cl, "xxleandro") == []   # 4 chars: no typo tolerance; not a substring
    assert buscar(cl, "leandropenichexy") == []   # two typos


def test_typo_only_ranks_after_substring_and_exact(web_ctx):
    cl = yo(web_ctx)
    hacer(web_ctx, "a@x.com", "Zeta", "Uno", "xx.marcos")        # substring
    hacer(web_ctx, "b@x.com", "Zeta", "Dos", "marcus")           # typo only
    hacer(web_ctx, "c@x.com", "Zeta", "Tres", "marcos")          # exact normalized
    assert [p["usuario"] for p in buscar(cl, "marcos")] == ["marcos", "xx.marcos", "marcus"]


def test_name_typo_tolerance_from_five_chars(web_ctx):
    cl = yo(web_ctx)
    hacer(web_ctx, "g@x.com", "Gabriela", "Mendoza", "gabi.m")
    assert [p["usuario"] for p in buscar(cl, "gabriella")] == ["gabi.m"]
    assert [p["usuario"] for p in buscar(cl, "mendosa")] == ["gabi.m"]
    assert buscar(cl, "gabx") == []


def test_not_findable_only_exact_normalized_username(web_ctx):
    cl = yo(web_ctx)
    hacer(web_ctx, "p@x.com", "Leandro", "Peniche", "leandro.peniche", buscable_por_nombre=False)
    assert [p["usuario"] for p in buscar(cl, "leandropeniche")] == ["leandro.peniche"]
    assert [p["usuario"] for p in buscar(cl, "leandro peniche")] == ["leandro.peniche"]
    assert buscar(cl, "peniche") == [] and buscar(cl, "leandropenichea") == [] and buscar(cl, "leandro") == []
