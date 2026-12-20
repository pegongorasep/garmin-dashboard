"""Celebraciones C4: logros y contadores (tabla `logros`, `web/logros.py`, `ui.logros`, perfil de grupo, descarga y borrado)."""
import io
import json
import zipfile
from datetime import date, timedelta
from pathlib import Path

import sqlalchemy as sa
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect

from ayudas import HOY, listo, tres, uid_de
from test_web_cuentas_prueba import TODAS, accion, admin_listo, cuenta_nueva
from test_web_persona import falso
from web import cuenta, datos_prueba, logros, persona
from web.modelos import Coach, Logro, MiembroGrupo, Usuario

LUN = date(2026, 11, 23)


def sem(i, hechas, total=3, estado=None, **extra):
    ini = LUN + timedelta(weeks=i)
    estado = estado or ("pasada" if i < 0 else "actual" if i == 0 else "futura")
    return {"inicio": ini.isoformat(), "estado": estado, "stats": {"minutos": 60}, "plan": {"hechas": hechas, "total": total}, **extra}


def datos(*semanas, plan="2026-10-26", carreras=0):
    return {"generado": LUN.isoformat(), "semanas_hoy": list(semanas), "plan": {"inicio": plan}, "carreras": [{}] * carreras}


def filas(ctx, uid, tipo=None):
    with ctx.sesiones() as db:
        q = sa.select(Logro.tipo, Logro.clave, Logro.detalle).where(Logro.usuario_id == uid).order_by(Logro.tipo, Logro.clave)
        return [tuple(r) for r in db.execute(q if tipo is None else q.where(Logro.tipo == tipo))]


# --- qué cuenta (puro) ---

def test_semana_completa_solo_con_todas_las_sesiones_y_plan():
    s, _ = logros.completos(datos(sem(-3, 3), sem(-2, 2), sem(-1, 0, total=0), {**sem(-4, 3), "plan": None}, {**sem(-5, 3), "antes_plan": True}))
    assert list(s) == [sem(-3, 3)["inicio"]] and s[sem(-3, 3)["inicio"]] == {"sesiones": 3, "minutos": 60}


def test_semana_repetida_cuenta_por_lunes():
    s, _ = logros.completos(datos(sem(-2, 3), sem(-1, 3)))   # misma semana del plan, dos lunes
    assert len(s) == 2


def test_plan_terminado_regla_de_dos_tercios():
    def p(*hechas):   # una semana por cada número, la última ya pasada
        return datos(*[sem(i - len(hechas), h) for i, h in enumerate(hechas)])
    assert list(logros.completos(p(3, 3, 3, 3))[1]) == ["2026-10-26"]
    assert logros.completos(p(3, 3, 0, 0, 0, 0))[1] == {}                  # 6/18 pasó la última semana pero no llega a 2/3
    assert logros.completos(p(3, 3, 3, 3, 0, 0))[1]["2026-10-26"] == {"semanas": 6, "hechas": 12, "total": 18}   # justo 2/3
    # la última semana en curso: no está terminado hasta completarla
    assert logros.completos(datos(sem(-1, 3), sem(0, 2)))[1] == {}
    assert list(logros.completos(datos(sem(-1, 3), sem(0, 3)))[1]) == ["2026-10-26"]
    assert logros.completos(datos(sem(-1, 3), {**sem(0, 3), "plan": None}))[1] != {}   # una pausa al final no la cuenta
    assert logros.completos({"generado": LUN.isoformat(), "semanas_hoy": [], "plan": {}})[1] == {}


# --- registrar ---

def test_registrar_es_idempotente_y_cambiar_de_plan_no_pierde_la_cuenta(web_ctx):
    uid, _ = listo(web_ctx, "a@x.com")
    with web_ctx.sesiones() as db:
        d = datos(sem(-2, 3), sem(-1, 3), sem(0, 1))
        logros.registrar(db, uid, d)
        logros.registrar(db, uid, d)
        assert [c for t, c, _ in filas(web_ctx, uid, "semana")] == [sem(-2, 3)["inicio"], sem(-1, 3)["inicio"]]
        # plan nuevo: otras semanas (y una repetida de otro lunes); lo anterior se queda
        logros.registrar(db, uid, datos(sem(0, 3), plan="2026-11-23"))
        assert len(filas(web_ctx, uid, "semana")) == 3
        assert logros.resumen(db, uid, d) == {"semanas": 3, "planes": 1, "carreras": 0}   # el plan nuevo de una semana también quedó terminado


def test_la_semana_en_curso_se_quita_si_deja_de_estar_completa_y_las_pasadas_no(web_ctx):
    uid, _ = listo(web_ctx, "a@x.com")
    with web_ctx.sesiones() as db:
        logros.registrar(db, uid, datos(sem(-1, 3), sem(0, 3)))
        assert len(filas(web_ctx, uid, "semana")) == 2
        logros.registrar(db, uid, datos(sem(-1, 1), sem(0, 2)))   # la pasada ya no se revisa; la actual ya no está completa
        assert [c for _, c, _ in filas(web_ctx, uid, "semana")] == [sem(-1, 3)["inicio"]]


def test_registrar_sin_cambios_no_escribe_nada(web_ctx):
    uid, _ = listo(web_ctx, "a@x.com")
    d = datos(sem(-1, 3), sem(0, 3))
    sentencias = []
    with web_ctx.sesiones() as db:
        logros.registrar(db, uid, d)
        sa.event.listen(db.get_bind(), "before_cursor_execute", lambda c, cur, st, *a: sentencias.append(st.split(None, 1)[0].upper()))
        logros.registrar(db, uid, d)
        logros.registrar(db, uid, datos(sem(-1, 3), sem(0, 3), plan="2026-10-26"))
        assert not {"INSERT", "DELETE", "UPDATE", "COMMIT"} & set(sentencias) and "SELECT" in sentencias
        logros.registrar(db, uid, datos(sem(-1, 3), sem(0, 1)))   # ahora sí hay algo que quitar
        assert "DELETE" in sentencias


def test_dos_registros_a_la_vez_no_chocan_y_un_fallo_no_truena(web_ctx):
    uid, _ = listo(web_ctx, "a@x.com")
    d = datos(sem(-1, 3))
    with web_ctx.sesiones() as db1, web_ctx.sesiones() as db2:
        logros.registrar(db1, uid, d)
        logros._insertar(db2, [{"usuario_id": uid, "tipo": "semana", "clave": sem(-1, 3)["inicio"], "fecha": LUN, "detalle": {}, "creado": None}])
        db2.commit()   # la fila ya existía: ON CONFLICT DO NOTHING
        logros.registrar(db2, uid, {"generado": "roto"})   # no truena ni deja la sesión rota
        logros.registrar(db2, uid, d)
    assert len(filas(web_ctx, uid, "semana")) == 1


# --- de punta a punta ---

def test_data_json_cuenta_semanas_y_solo_la_propia_persona_escribe(web_ctx):
    _, adm = admin_listo(web_ctx)
    web_ctx.app.state.reloj = lambda: HOY
    u, suyo = cuenta_nueva(web_ctx, adm)
    accion(adm, "llenar", u, historial="constante", **TODAS)
    with web_ctx.sesiones() as db:   # un coach (el admin) mira primero: no escribe
        db.add(Coach(atleta_id=u.id, coach_id=uid_de(web_ctx, "pedro@example.com")))
        db.commit()
    assert adm.get(f"/a/{u.id}/data.json").json()["ui"]["logros"] == {"semanas": 0, "planes": 0, "carreras": 0}
    assert filas(web_ctx, u.id) == []
    d = suyo.get("/data.json").json()
    pasadas = [s for s in d["semanas_hoy"] if s["estado"] == "pasada" and (s.get("plan") or {}).get("total")]
    assert pasadas and d["ui"]["logros"]["semanas"] == len(filas(web_ctx, u.id, "semana")) >= len(pasadas)
    assert adm.get(f"/a/{u.id}/data.json").json()["ui"]["logros"] == d["ui"]["logros"]   # el coach lo ve, ya registrado
    n = d["ui"]["logros"]["semanas"]
    accion(adm, "semana", u)   # completar la actual suma una más, sin caché vieja
    assert suyo.get("/data.json").json()["ui"]["logros"]["semanas"] == n + 1


def test_reiniciar_y_borrar_dejan_sin_logros_y_la_descarga_los_trae(web_ctx):
    _, adm = admin_listo(web_ctx)
    web_ctx.app.state.reloj = lambda: HOY
    u, suyo = cuenta_nueva(web_ctx, adm)
    accion(adm, "llenar", u, historial="constante", **TODAS)
    suyo.get("/data.json")
    assert filas(web_ctx, u.id)
    with web_ctx.sesiones() as db:
        z = zipfile.ZipFile(io.BytesIO(cuenta.zip_de(db, db.get(Usuario, u.id))))
        bajados = json.loads(z.read("logros.json"))
    assert [(g["tipo"], g["clave"]) for g in bajados] == [(t, c) for t, c, _ in filas(web_ctx, u.id)]
    with web_ctx.sesiones() as db:
        cuenta.borrar_cuenta(db, db.get(Usuario, u.id))
    assert filas(web_ctx, u.id) == []
    u2, suyo2 = cuenta_nueva(web_ctx, adm, "luis")
    accion(adm, "llenar", u2, historial="constante", **TODAS)
    suyo2.get("/data.json")
    assert filas(web_ctx, u2.id)
    with web_ctx.sesiones() as db:
        datos_prueba.reiniciar(db, db.get(Usuario, u2.id))
    assert filas(web_ctx, u2.id) == []


# --- el grupo: nada se filtra ---

def _perfil(web_ctx, plan, act, pausa=False):
    """El perfil de a (con 2 semanas y 1 plan registrados) visto por b, su compañero de grupo."""
    ua = uid_de(web_ctx, "a@x.com")
    with web_ctx.sesiones() as db:
        db.execute(sa.delete(Logro))
        db.add_all([Logro(usuario_id=ua, tipo="semana", clave=f"2026-11-{9 + 7 * i:02d}", fecha=date(2026, 11, 9 + 7 * i), detalle={}) for i in range(2)]
                   + [Logro(usuario_id=ua, tipo="plan", clave="2026-10-26", fecha=date(2026, 11, 1), detalle={})])
        u = db.get(Usuario, ua)
        u.compartir_plan, u.compartir_actividades = plan, act
        for m in db.query(MiembroGrupo).filter(MiembroGrupo.usuario_id == ua):
            m.pausado = pausa
        db.commit()
    return web_ctx.b.get(f"/api/juntos/persona/{ua}")


def test_perfil_de_grupo_solo_muestra_lo_que_comparte(web_ctx, monkeypatch):
    a, web_ctx.b, c, gid = tres(web_ctx)
    falso(monkeypatch, {})
    calcular = persona.calculo.calcular
    monkeypatch.setattr(persona.calculo, "calcular_base", lambda db, u, *x, **k: {**calcular(db, u), "carreras": [{}, {}, {}]})
    esperado = {(True, True): {"semanas": 2, "planes": 1, "carreras": 3}, (True, False): {"semanas": 2, "planes": 1},
                (False, True): {"carreras": 3}, (False, False): None}
    for (plan, act), logros_ in esperado.items():
        r = _perfil(web_ctx, plan, act)
        assert r.status_code == 200 and r.json()["logros"] == logros_, (plan, act)
    assert _perfil(web_ctx, True, True, pausa=True).json()["logros"] is None   # en pausa no sale nada


# --- la migración ---

def test_migracion_0024_de_ida_y_vuelta_con_datos(tmp_path):
    raiz = Path(__file__).resolve().parent.parent
    eng = create_engine(f"sqlite:///{tmp_path / 'm.db'}")
    cfg = Config(str(raiz / "web" / "alembic.ini"))
    cfg.set_main_option("script_location", str(raiz / "web" / "alembic"))
    with eng.begin() as con:
        cfg.attributes["connection"] = con
        command.upgrade(cfg, "0023")
        con.execute(sa.text("INSERT INTO usuarios (correo, es_admin, creado, sensor, sin_plan, compartir_actividades, compartir_plan, historial_pendiente) VALUES ('a@x.com', 0, '2026-11-01', 'banda', 0, 1, 1, 0)"))   # raw SQL: the ORM table already has later columns
        command.upgrade(cfg, "0024")
        con.execute(sa.text("INSERT INTO logros (usuario_id, tipo, clave, fecha, detalle, creado) VALUES (1, 'semana', '2026-11-16', '2026-11-16', '{}', '2026-11-20')"))
        assert any(set(u["column_names"]) == {"usuario_id", "tipo", "clave"} for u in inspect(con).get_unique_constraints("logros"))
        command.downgrade(cfg, "0023")
        assert "logros" not in inspect(con).get_table_names() and con.execute(sa.text("SELECT count(*) FROM usuarios")).scalar() == 1
        command.upgrade(cfg, "head")
        assert "logros" in inspect(con).get_table_names()
