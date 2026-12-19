"""R1 (docs/PLAN_TIENDAS.md): the store reviewers' demo world and their fixed sign-in code."""
import json
from datetime import timedelta

import pytest
import sqlalchemy as sa

from ayudas import HOY, csrf_de, liga, listo, post_grupos
from web import auth, demo_mundo, reglas_uso, uso
from web.modelos import (ChatMensaje, ChatReaccion, Comentario, Grupo, MiembroGrupo, Plan, Premio, UsoDiario, Usuario, Viaje, ahora)

CORREO = "revisor@revisor.test"
CODIGO = "unico-codigo-largo-2026"
UA = {"user-agent": "Mozilla/5.0 AhiLaLlevasApp/1.0 (android)"}


@pytest.fixture
def mundo(web_ctx, tmp_path):
    web_ctx.settings.revisor_correo = CORREO
    web_ctx.settings.revisor_codigo_hash = auth.hash_token(CODIGO)
    web_ctx.settings.fotos_dir = str(tmp_path)
    web_ctx.app.state.reloj = lambda: HOY
    return web_ctx


def entrar_web(cl, correo=CORREO, codigo=CODIGO):
    return cl.post("/entrar/codigo", data={"csrf": csrf_de(cl.get("/entrar").text), "correo": correo, "codigo": codigo})


def revisor_id(ctx):
    with ctx.sesiones() as db:
        return db.scalar(sa.select(Usuario.id).where(Usuario.correo == CORREO))


def test_el_codigo_fijo_entra_y_el_mundo_esta_armado(mundo):
    mundo.settings.exigir_reglas = True   # the gate is on: the world must already have the rules accepted
    cl = mundo.cliente()
    r = entrar_web(cl)
    assert r.status_code == 303 and r.headers["location"] in ("/", "/instalar?siguiente=/")   # no /perfil, no rules gate: all done for them
    assert cl.get("/").status_code == 200
    assert cl.get("/reglas").status_code == 200
    with mundo.sesiones() as db:
        correos = sorted(u.correo for u in db.scalars(sa.select(Usuario)))
        assert correos == sorted([CORREO] + [f"{c}@demo.test" for c in ("ana", "beto", "carla", "dani")])
        assert all(u.reglas_aceptadas is not None and u.verificado is not None for u in db.scalars(sa.select(Usuario)))
        assert db.scalar(sa.select(sa.func.count()).select_from(Plan)) == 5
        g = db.scalars(sa.select(Grupo)).one()
        assert db.scalar(sa.select(sa.func.count()).select_from(MiembroGrupo).where(MiembroGrupo.grupo_id == g.id)) == 5
        assert db.scalar(sa.select(Viaje.id).where(Viaje.grupo_id == g.id)) is not None
        fotos = db.scalars(sa.select(ChatMensaje).where(ChatMensaje.foto_clave.isnot(None))).all()
        assert len(fotos) == 2
        textos = [m.texto for m in db.scalars(sa.select(ChatMensaje).where(ChatMensaje.tipo == "persona")) if m.texto]
        assert any("@{" in t for t in textos)   # a mention
        assert db.scalar(sa.select(sa.func.count()).select_from(ChatMensaje).where(ChatMensaje.tipo == "auto")) >= 3
        assert db.scalar(sa.select(sa.func.count()).select_from(ChatReaccion)) >= 5
        assert db.scalar(sa.select(sa.func.count()).select_from(Comentario)) >= 5
        assert db.scalar(sa.select(Premio.id).where(Premio.usuario_id == revisor_id(mundo), Premio.zona == "yucatan",
                                                    Premio.clave == "baile1")) is not None
    assert cl.get(f"/api/grupos/{g.id}/chat").status_code == 200
    assert cl.get("/api/juntos/feed").json()["items"]   # their friends' runs of this week
    assert cl.get("/data.json").status_code == 200


def test_codigo_malo_o_de_otra_cuenta_no_entra(mundo):
    assert entrar_web(mundo.cliente(), codigo="otro-codigo").status_code == 400
    assert entrar_web(mundo.cliente(), codigo="").status_code == 400
    # the code is not a key to any other account, real or invented
    with mundo.sesiones() as db:
        db.add(Usuario(correo="ana@x.com", verificado=ahora()))
        db.commit()
    for correo in ("ana@x.com", "ana@demo.test", "otra@revisor.test", "nueva@x.com"):
        assert entrar_web(mundo.cliente(), correo=correo).status_code == 400
    with mundo.sesiones() as db:
        assert db.scalar(sa.select(Usuario.id).where(Usuario.correo == "otra@revisor.test")) is None


def test_sin_hash_el_codigo_esta_apagado(mundo):
    mundo.settings.revisor_codigo_hash = ""
    assert entrar_web(mundo.cliente()).status_code == 400
    assert entrar_web(mundo.cliente(), codigo="").status_code == 400
    with mundo.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(Usuario)) == 0   # nothing was built


def test_una_direccion_real_no_puede_ser_la_del_revisor(mundo):
    mundo.settings.revisor_correo = "alguien@gmail.com"   # misconfigured: the fixed code must never open a real inbox's account
    assert not demo_mundo.activo(mundo.settings)
    assert entrar_web(mundo.cliente(), correo="alguien@gmail.com").status_code == 400


def test_limite_de_intentos_por_ip(mundo):
    cl = mundo.cliente()
    for _ in range(10):
        assert entrar_web(cl, codigo="mal").status_code == 400
    assert entrar_web(cl).status_code == 400   # even the right code waits once the limit is reached


def test_entrada_de_la_app_nativa(mundo):
    cl = mundo.cliente()
    mal = cl.post("/api/app/entrar", content=json.dumps({"correo": CORREO, "codigo": "mal"}), headers=UA)
    assert mal.status_code == 400
    ana = cl.post("/api/app/entrar", content=json.dumps({"correo": "ana@demo.test", "codigo": CODIGO}), headers=UA)
    assert ana.status_code == 400
    r = cl.post("/api/app/entrar", content=json.dumps({"correo": CORREO, "codigo": CODIGO}), headers=UA)
    assert r.status_code == 200 and r.json()["nuevo"] is False
    otro = mundo.cliente()
    otro.cookies.set(auth.COOKIE_SESION, r.json()["sesion"])
    assert otro.get("/api/juntos/feed").status_code == 200


def test_aislamiento_de_la_gente_real(mundo):
    real_id, real = listo(mundo, "real@x.com")
    mundo.app.state.reloj = lambda: HOY
    mundo.settings.exigir_reglas = True
    with mundo.sesiones() as db:
        reglas_uso.aceptar(db, db.get(Usuario, real_id))
    rev = mundo.cliente()
    assert entrar_web(rev).status_code == 303
    with mundo.sesiones() as db:
        gid = db.scalars(sa.select(Grupo)).one().id
        db.add(UsoDiario(usuario_id=revisor_id(mundo), dia=HOY.date(), evento="abrir", veces=3))
        db.commit()
    # the real person sees nothing of the demo world
    assert real.get("/api/grupos").json() in ([], {"grupos": []}) or not real.get("/api/grupos").json().get("grupos")
    assert real.get("/api/juntos/feed").json()["items"] == []
    assert real.get(f"/api/grupos/{gid}/chat").status_code == 404
    assert real.get(f"/grupos/{gid}").status_code == 404
    # even with an invite link made by the reviewer, a real account cannot join
    token = liga(rev, gid)
    assert real.get(f"/grupos/unirse/{token}").status_code == 404
    assert post_grupos(real, f"/grupos/unirse/{token}").status_code == 404
    with mundo.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(MiembroGrupo).where(MiembroGrupo.usuario_id == real_id)) == 0
        # stats: the demo accounts are not counted
        r = uso.resumen(db, HOY.date(), 30)
        assert r["cifras"]["cuentas"] == 1 and r["cifras"]["d30"] == 0   # only the real one exists as a counted account
    # no email, no push: nothing was sent to anyone
    assert [e for e in mundo.enviados if e[0].endswith(".test")] == []
    assert mundo.push_enviados == []


def test_la_gente_de_la_demo_no_cuenta_en_el_reporte_de_premios(mundo):
    from web import premios
    entrar_web(mundo.cliente())
    with mundo.sesiones() as db:
        assert premios.reporte(db).endswith("personas: 0")


def test_se_renueva_sola_con_mas_de_siete_dias(mundo):
    assert entrar_web(mundo.cliente()).status_code == 303
    with mundo.sesiones() as db:
        g = db.scalars(sa.select(Grupo)).one()
        primero, viejo = g.id, g.creado
        assert abs((viejo - HOY.replace(tzinfo=None)).total_seconds()) < 5
    assert entrar_web(mundo.cliente()).status_code == 303   # fresh: nothing is rebuilt
    with mundo.sesiones() as db:
        assert db.scalars(sa.select(Grupo)).one().id == primero
    mundo.app.state.reloj = lambda: HOY + timedelta(days=8)
    assert entrar_web(mundo.cliente()).status_code == 303
    with mundo.sesiones() as db:
        g = db.scalars(sa.select(Grupo)).one()
        assert g.creado > viejo + timedelta(days=7)   # a new group, dated 8 days later
        assert db.scalar(sa.select(sa.func.count()).select_from(Usuario)) == 5   # the same five people
        assert db.scalar(sa.select(sa.func.count()).select_from(MiembroGrupo)) == 5


def test_el_admin_lo_reinicia_desde_el_panel(mundo):
    _, admin = listo(mundo, "pedro@example.com")   # ADMIN_CORREO of the test
    mundo.app.state.reloj = lambda: HOY
    assert "Reset demo world" in admin.get("/admin", headers={"Accept-Language": "en"}).text
    r = admin.post("/admin/demo/reiniciar", data={"csrf": csrf_de(admin.get("/admin").text)})
    assert r.status_code == 200 and "Mundo de demostración listo" in r.text
    with mundo.sesiones() as db:
        assert db.scalar(sa.select(sa.func.count()).select_from(MiembroGrupo)) == 5
        assert db.scalar(sa.select(sa.func.count()).select_from(Usuario)) == 6   # + the admin
    assert admin.post("/admin/demo/reiniciar", data={}).status_code == 403   # CSRF
    # a normal person cannot
    _, otro = listo(mundo, "otro@x.com")
    assert otro.post("/admin/demo/reiniciar", data={"csrf": csrf_de(otro.get("/").text)}).status_code in (403, 404)


def test_el_cli_reinicia_y_sin_correo_falla(mundo, capsys):
    from web import cli
    assert cli.main(["demo-reiniciar"], settings=mundo.settings, motor=mundo.motor) == 0
    assert "5 cuentas" in capsys.readouterr().out
    mundo.settings.revisor_correo = ""
    assert cli.main(["demo-reiniciar"], settings=mundo.settings, motor=mundo.motor) == 1
