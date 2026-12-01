"""Barra F1: una sola barra de 0 a 100 % para los 12 meses del historial (sondeos en cada punto del recorrido)."""
import re
from datetime import timedelta

import pytest

from web import conexion, sincronizar, sync_web
from web.modelos import Sincronizacion, Usuario, ahora
from ayudas import _instr, entrar, listo, paquete_chico, subir, token_tubo as token, usuario_amigo, auth_tubo, V2


@pytest.fixture
def gh(gh_con_secretos):
    return gh_con_secretos


def _persona(ctx):
    """Una persona conectada (repo 777, instalación 55) con sesión, y el admin; devuelve (cliente, id, admin)."""
    uid = usuario_amigo(ctx, repo_id=777)
    with ctx.sesiones() as db:
        db.get(Usuario, uid).gh_instalacion = 55
        db.commit()
    cl = ctx.cliente()
    entrar(ctx, cl, "amigo@x.com")
    _, adm = listo(ctx, "pedro@example.com")
    return cl, uid, adm


def _comprobacion(ctx, uid):
    with ctx.sesiones() as db:
        db.add(Sincronizacion(usuario_id=uid, tipo="comprobacion", estado="esperando"))
        db.commit()
    _instr(ctx, V2, run_id="3")
    return subir(ctx.cliente(), token(ctx, run_id="3"), paquete_chico())


def _avance(ctx, run, paso, **extra):
    return ctx.cliente().post("/api/tubo/avance", json={"paso": paso, **extra}, headers=auth_tubo(token(ctx, run_id=str(run))))


class Sondeo:
    """Sondea /api/sync y /admin/sync/<id> y vigila: siempre vivo, porcentaje que no baja y menor a 100 hasta el final."""
    def __init__(self, cl, adm, uid):
        self.cl, self.adm, self.uid, self.ultimo, self.visto = cl, adm, uid, 0, []

    def __call__(self, final=False):
        a, b = self.cl.get("/api/sync").json()["sinc"], self.adm.get(f"/admin/sync/{self.uid}").json()["sinc"]
        assert a == b or a["terminada_hace_s"] is not None
        for s in (a, b):
            assert s is not None, "la franja se quedó sin estado"
            assert s["porcentaje"] >= self.ultimo, s
            if final:
                assert s["estado"] == "ok" and s["porcentaje"] == 100
            else:
                assert s["estado"] in ("esperando", "corriendo") and s["porcentaje"] < 100, s
        self.ultimo = a["porcentaje"]
        self.visto.append(a)
        return a


def test_recorrido_completo_de_12_bloques_nunca_pierde_la_franja(ctx, gh, monkeypatch):
    cl, uid, adm = _persona(ctx)
    assert _comprobacion(ctx, uid).status_code == 200
    sondear = Sondeo(cl, adm, uid)
    sondear()
    disparar = conexion.disparar
    for mes in range(12):
        run = 100 + mes
        s = sondear()
        assert s["tipo"] == "historial" and s["mes"] == {"n": mes + 1, "total": 12}
        assert f"mes {mes + 1} de 12" in s["texto"]
        _instr(ctx, {"motor_version": 3}, run_id=str(run))
        assert sondear()["mes"]["n"] == mes + 1
        for paso, extra in (("busca", {}), ("encuentra", {"total": 4}), ("detalles", {"hechos": 2, "total": 4}), ("sube", {})):
            _avance(ctx, run, paso, **extra)
            assert f"mes {mes + 1} de 12" in sondear()["texto"]
        monkeypatch.setattr(conexion, "disparar", lambda *a, **k: None)   # el disparo aún no crea nada
        assert subir(ctx.cliente(), token(ctx, run_id=str(run)), paquete_chico()).status_code == 200
        monkeypatch.setattr(conexion, "disparar", disparar)
        if mes < 11:
            entre = sondear()   # entre «mes terminado» y «siguiente mes pedido»
            assert entre["estado"] == "esperando" and entre["mes"]["n"] == mes + 2 and "mes %d de 12" % (mes + 2) in entre["texto"]
        _avance(ctx, run, "termina")   # el aviso tardío de la corrida vieja no toca nada
        if mes < 11:
            sondear()
            with ctx.sesiones() as db:
                assert db.query(Sincronizacion).filter_by(estado="corriendo").count() == 0
            with ctx.sesiones() as db:
                u = db.get(Usuario, uid)
                disparar(db, u, "historial", ctx.app.state.github_app)   # y ahora sí se pide el siguiente
    s = sondear(final=True)
    assert s["texto"] == "✓ Todo al día" and s["mes"]["n"] == 12
    with ctx.sesiones() as db:
        assert db.get(Usuario, uid).historial_pendiente is False


def test_avance_y_fallo_tardios_no_tocan_la_corrida_del_mes_siguiente(ctx, gh):
    cl, uid, adm = _persona(ctx)
    _comprobacion(ctx, uid)   # la corrida 3 ya cerró y el mes 1 quedó esperando (sin corrida)
    assert _avance(ctx, 3, "termina").status_code == 200
    assert _avance(ctx, 3, "arranca", error="otra").status_code == 200
    with ctx.sesiones() as db:
        s = db.query(Sincronizacion).filter_by(tipo="historial").one()
        assert (s.estado, s.paso, s.error) == ("esperando", None, None)
    # con un run_id desconocido sigue como siempre: cae en la viva sin corrida
    _avance(ctx, 50, "prepara")
    with ctx.sesiones() as db:
        assert db.query(Sincronizacion).filter_by(tipo="historial").one().paso == "prepara"


def test_pasados_180_s_sin_siguiente_mes_hay_error_y_reintentar_dispara(ctx, gh):
    cl, uid, adm = _persona(ctx)
    _comprobacion(ctx, uid)
    with ctx.sesiones() as db:   # se pierde el disparo: ni siguiente mes ni nada vivo
        db.query(Sincronizacion).filter_by(tipo="historial").delete()
        com = db.query(Sincronizacion).one()
        com.terminada = ahora() - timedelta(seconds=60)
        db.commit()
    s = cl.get("/api/sync").json()["sinc"]
    assert s["estado"] == "esperando" and s["mes"] == {"n": 1, "total": 12}
    with ctx.sesiones() as db:
        db.query(Sincronizacion).one().terminada = ahora() - timedelta(seconds=sync_web.ESPERA_SIGUIENTE_S + 5)
        db.commit()
    s = cl.get("/api/sync").json()["sinc"]
    assert s["estado"] == "error" and s["texto"] == "Falta tu historial" and s["accion"]["post"] == {"url": "/api/sync", "tipo": "historial"}
    gh.secs = ["PERSONAL_API_KEY"]
    n = len(gh.disparos)
    tk = re.search(r'data-campo="([^"]+)"', cl.get("/perfil").text).group(1)   # el token de la franja
    r = cl.post("/api/sync", data={"csrf": tk, "tipo": "historial"}).json()
    assert r["nueva"] is True and r["sinc"]["tipo"] == "historial" and len(gh.disparos) == n + 1


def test_sin_github_app_no_hay_estado_entre_meses(ctx):
    uid = usuario_amigo(ctx, repo_id=777)
    with ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        u.gh_instalacion, u.historial_pendiente = 55, True
        db.add(Sincronizacion(usuario_id=uid, tipo="comprobacion", estado="ok", terminada=ahora()))
        db.commit()
    cl = ctx.cliente()
    entrar(ctx, cl, "amigo@x.com")
    assert cl.get("/api/sync").json()["sinc"]["estado"] == "ok"   # lo de siempre: ni «esperando» ni error inventados


def test_indice_del_mes_cruza_la_medianoche_y_el_motor_viejo(ctx):
    hoy = ahora().date()
    u = Usuario(correo="x@x.mx", historial_pendiente=True, historial_hasta=(hoy - timedelta(days=31 * 3)).isoformat())
    s = Sincronizacion(tipo="historial", estado="corriendo", hasta=(hoy - timedelta(days=62)).isoformat(), creada=ahora() - timedelta(days=0))
    assert sincronizar.indice_mes(s, u, hoy) == 2
    s.creada = ahora() + timedelta(days=1)   # la corrida arrancó después de medianoche: sigue siendo el mismo mes
    assert sincronizar.indice_mes(s, u, hoy) == 2
    assert sincronizar.indice_mes(Sincronizacion(tipo="historial", estado="esperando", creada=ahora()), u, hoy) == 3   # aún no arranca
    assert sincronizar.indice_mes(Sincronizacion(tipo="historial", estado="corriendo", run_id=5, creada=ahora()), u, hoy) is None   # motor viejo


def test_comprobacion_a_historial_y_motor_viejo(ctx, gh):
    cl, uid, adm = _persona(ctx)
    with ctx.sesiones() as db:
        db.add(Sincronizacion(usuario_id=uid, tipo="comprobacion", estado="corriendo", paso="busca"))
        db.commit()
    s = cl.get("/api/sync").json()["sinc"]
    assert s["tipo"] == "comprobacion" and s["mes"] is None and "mes" not in s["texto"]
    with ctx.sesiones() as db:   # motor viejo: historial con corrida y sin `hasta`
        db.query(Sincronizacion).delete()
        db.add(Sincronizacion(usuario_id=uid, tipo="historial", estado="corriendo", paso="detalles", hechos=6, total=12, run_id=9))
        db.commit()
    s = cl.get("/api/sync").json()["sinc"]
    assert s["mes"] is None and s["porcentaje"] == 52 and s["texto"].endswith("(bajamos 365 días)")


def test_error_a_media_cadena_queda_donde_iba_y_el_reintento_sigue(ctx, gh):
    cl, uid, adm = _persona(ctx)
    _comprobacion(ctx, uid)
    _instr(ctx, {"motor_version": 3}, run_id="200")
    _avance(ctx, 200, "detalles", hechos=2, total=4)
    antes = cl.get("/api/sync").json()["sinc"]["porcentaje"]
    _avance(ctx, 200, "detalles", error="otra")
    s = cl.get("/api/sync").json()["sinc"]
    assert s["estado"] == "error" and s["mes"]["n"] == 1 and 0 < s["porcentaje"] < 100 and s["porcentaje"] >= antes - 0.1
    assert s["accion"]["post"]["tipo"] == "historial"


def test_el_mes_siguiente_nace_entre_las_dos_consultas_del_sondeo(ctx, gh, monkeypatch):
    cl, uid, _ = _persona(ctx)
    assert _comprobacion(ctx, uid).status_code == 200   # deja el primer mes pedido (vivo)
    monkeypatch.setattr(sync_web.sincronizar, "actual", lambda *a, **k: None)   # la consulta de la viva llegó un instante antes
    s = cl.get("/api/sync").json()["sinc"]
    assert s["estado"] == "esperando" and s["tipo"] == "historial" and s["mes"]["n"] == 1


# --- E2: el historial termina cuando Garmin ya no tiene más
def _mes_con_subida(ctx, uid, run, cab=None):
    _instr(ctx, {"motor_version": 3}, run_id=str(run))
    tok = auth_tubo(token(ctx, run_id=str(run)))
    return ctx.cliente().post("/api/tubo/subida", content=__import__("json").dumps(paquete_chico()).encode(),
                              headers={**tok, "Content-Type": "application/json", **(cab or {})})


def _estado(ctx, uid):
    with ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        return u.historial_pendiente, u.historial_hasta


def test_el_fin_en_el_mes_1_cierra_el_historial_al_100_sin_pedir_otro(ctx, gh):
    cl, uid, adm = _persona(ctx)
    _comprobacion(ctx, uid)
    n = len(gh.disparos)
    assert _mes_con_subida(ctx, uid, 101, {"X-Historial-Fin": "1"}).status_code == 200
    assert len(gh.disparos) == n and _estado(ctx, uid) == (False, None)
    for s in (cl.get("/api/sync").json()["sinc"], adm.get(f"/admin/sync/{uid}").json()["sinc"]):
        assert s["estado"] == "ok" and s["porcentaje"] == 100 and s["texto"] == "✓ Todo al día" and s["mes"]["n"] == 12
    with ctx.sesiones() as db:
        assert sync_web._entre_meses(db, ctx.app.state.settings, db.get(Usuario, uid), lambda k, **v: k) is None
        assert sincronizar.actual(db, uid) is None
    _avance(ctx, 101, "termina")   # aviso tardío y reintento de la misma subida: nada se rompe
    assert _mes_con_subida(ctx, uid, 101, {"X-Historial-Fin": "1"}).status_code == 200
    assert _estado(ctx, uid) == (False, None) and len(gh.disparos) == n
    with ctx.sesiones() as db:
        assert db.query(Sincronizacion).filter(Sincronizacion.estado.in_(("esperando", "corriendo"))).count() == 0


@pytest.mark.parametrize("cab", [{}, {"X-Historial-Fin": "0"}, {"X-Historial-Fin": "si"}, {"X-Historial-Fin": ""}])
def test_sin_cabecera_o_rara_sigue_pidiendo_el_siguiente_mes(ctx, gh, cab):
    cl, uid, _ = _persona(ctx)
    _comprobacion(ctx, uid)
    n = len(gh.disparos)
    assert _mes_con_subida(ctx, uid, 101, cab).status_code == 200
    pendiente, hasta = _estado(ctx, uid)
    assert pendiente is True and hasta is not None and len(gh.disparos) == n + 1


def test_la_cabecera_en_un_tipo_normal_se_ignora(ctx, gh):
    cl, uid, _ = _persona(ctx)
    with ctx.sesiones() as db:
        db.get(Usuario, uid).historial_pendiente = True
        db.add(Sincronizacion(usuario_id=uid, tipo="normal", estado="esperando"))
        db.commit()
    assert _mes_con_subida(ctx, uid, 7, {"X-Historial-Fin": "1"}).status_code == 200
    assert _estado(ctx, uid)[0] is True   # no era una bajada del historial
