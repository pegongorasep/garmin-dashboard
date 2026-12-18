"""Celebraciones C3: marcar / quitar una corrida como carrera a mano (POST /actividad/carrera), permisos, historial y plan nuevo."""
import copy
import json
from datetime import date

import planes_v6
from dashboard.ajustes import normalizar_config
from web import calculo, cambios, plan_nuevo, plan_vivo
from web.modelos import Ajustes, Cambio, Coach, DatoGarmin, Usuario
from ayudas import CONFIG, HOY as AHORA, enviar, listo

SECRETO = "id-garmin-secreto-77"


def con_corrida(web_ctx, uid, km=5.0):
    with web_ctx.sesiones() as db:
        db.add(DatoGarmin(usuario_id=uid, tipo="actividad", clave=SECRETO, contenido={
            "id": SECRETO, "es_carrera": True, "startTimeLocal": "2026-11-24 07:00:00", "activityType": {"typeKey": "running"},
            "distance": km * 1000, "duration": 1800.0, "averageHR": 150, **{f"hrTimeInZone_{z}": 360 for z in range(1, 6)}}))
        db.commit()


def dia(web_ctx, uid, **kw):
    with web_ctx.sesiones() as db:
        d = calculo.calcular(db, db.get(Usuario, uid), ahora_utc=AHORA, **kw)
    sem = d["semanas_hoy"][d["semana_hoy_idx"]]
    return d, next(x for x in sem["dias"] if x["fecha"] == "2026-11-24")["actividades"][0]


def marcar(cl, ref, valor, url="/actividad/carrera"):
    return enviar(cl, url, {"ref": ref, "valor": valor}, ir="/ajustes")


def test_la_bandera_del_tubo_no_cuenta_y_el_menu_trae_ref_sin_ids(web_ctx):
    uid, cl = listo(web_ctx)
    con_corrida(web_ctx, uid)
    d, fila = dia(web_ctx, uid)
    assert fila["carrera"] is False and d["carreras"] == [] and fila["ref"] and d["ui"]["carrera_url"] == "/actividad/carrera"
    assert SECRETO not in json.dumps(d)


def test_marcar_quitar_y_deshacer(web_ctx):
    uid, cl = listo(web_ctx)
    con_corrida(web_ctx, uid)
    ref = dia(web_ctx, uid)[1]["ref"]
    r = marcar(cl, ref, "si")
    assert r.status_code == 204
    d, fila = dia(web_ctx, uid)
    assert fila["carrera"] is True and [c["fecha"] for c in d["carreras"]] == ["2026-11-24"] and fila["icono"] == "medalla"
    with web_ctx.sesiones() as db:
        c = db.query(Cambio).filter_by(atleta_id=uid).order_by(Cambio.id.desc()).first()
        assert c.via == "web" and "carrera" in c.descripcion and any("carrera del 2026-11-24" in x for x in cambios.resumen(c))
    assert marcar(cl, ref, "no").status_code == 204
    assert dia(web_ctx, uid)[1]["carrera"] is False
    with web_ctx.sesiones() as db:   # deshacer el último cambio vuelve a marcarla
        cambios.deshacer(db, db.get(Usuario, uid), db.query(Cambio).filter_by(atleta_id=uid).order_by(Cambio.id.desc()).first().id)
    assert dia(web_ctx, uid)[1]["carrera"] is True


def test_csrf_ref_y_valor_invalidos(web_ctx):
    uid, cl = listo(web_ctx)
    con_corrida(web_ctx, uid)
    ref = dia(web_ctx, uid)[1]["ref"]
    assert cl.post("/actividad/carrera", data={"ref": ref, "valor": "si"}, follow_redirects=False).status_code == 403
    assert cl.post("/actividad/carrera", data={"csrf": "malo", "ref": ref, "valor": "si"}, follow_redirects=False).status_code == 403
    assert marcar(cl, "0000000000", "si").status_code == 404
    assert marcar(cl, ref, "quizas").status_code == 400
    assert dia(web_ctx, uid)[1]["carrera"] is False
    assert web_ctx.cliente().post("/actividad/carrera", data={}, follow_redirects=False).status_code in (303, 403)


def test_ajeno_404_y_coach_solo_con_permiso(web_ctx):
    uid, cl = listo(web_ctx)
    con_corrida(web_ctx, uid)
    ref = dia(web_ctx, uid)[1]["ref"]
    uid2, cl2 = listo(web_ctx, "b@x.com")
    assert marcar(cl2, ref, "si").status_code == 404                                    # su propia cuenta no tiene esa corrida
    assert marcar(cl2, ref, "si", f"/a/{uid}/actividad/carrera").status_code == 404     # sin ser su coach
    with web_ctx.sesiones() as db:
        db.add(Coach(atleta_id=uid, coach_id=uid2))
        db.commit()
    d, _ = dia(web_ctx, uid, pref=f"/a/{uid}", editable=True)
    assert d["ui"]["carrera_url"] == f"/a/{uid}/actividad/carrera"
    assert marcar(cl2, ref, "si", f"/a/{uid}/actividad/carrera").status_code == 204
    assert dia(web_ctx, uid)[1]["carrera"] is True
    with web_ctx.sesiones() as db:
        assert db.query(Cambio).filter_by(atleta_id=uid).order_by(Cambio.id.desc()).first().via == "coach"
    assert dia(web_ctx, uid, pref=f"/a/{uid}", editable=False)[0]["ui"]["carrera_url"] is None   # coach sin permiso de editar: no hay menú


def test_la_marca_no_toca_otras_claves_de_ajustes(web_ctx):
    uid, cl = listo(web_ctx)
    con_corrida(web_ctx, uid)
    antes = copy.deepcopy(CONFIG)
    marcar(cl, dia(web_ctx, uid)[1]["ref"], "si")
    with web_ctx.sesiones() as db:
        cfg = copy.deepcopy(db.get(Ajustes, uid).config)
    marcas = cfg["corrida"].pop("marcas_carrera")
    assert marcas == {"2026-11-24T07:00": True} and cfg == antes


def test_meta_que_se_suelta_se_guarda_como_carrera():
    nuevo = copy.deepcopy(CONFIG)
    nuevo["corrida"]["metas"] = [{"id": "a", "tipo": "carrera", "fecha": "2026-12-06", "distancia_km": 10, "nombre": "10K", "en_plan": True}]
    plan = {"start": "2026-11-09", "weeks": [{"n": 1, "sessions": []}], "meta": {}}
    out = plan_nuevo.crudo_nuevo(nuevo, plan, {"edad": "", "zona": "", "fecha": "2027-02-07"}, None)
    assert out["corrida"]["metas"] == [] and out["corrida"]["carreras"] == [{"fecha": "2026-12-06", "distancia_km": 10}]
    assert normalizar_config(out)["carreras_def"] == [{"fecha": "2026-12-06", "distancia_km": 10.0}]


def test_quitar_una_meta_ya_pasada_la_conserva_como_carrera():
    c = plan_vivo.agregar_carrera(CONFIG, "2026-11-14", 10, "10K")
    cfg = normalizar_config(c)
    mid = cfg["metas"][0]["id"]
    nuevo, _ = plan_vivo.quitar_meta_en_plan(c, planes_v6.generar(normalizar_config(CONFIG)), cfg, mid, date(2026, 11, 25))
    assert nuevo["corrida"]["metas"] == [] and normalizar_config(nuevo)["carreras_def"] == [{"fecha": "2026-11-14", "distancia_km": 10.0}]
    futura = plan_vivo.agregar_carrera(CONFIG, "2026-12-20", 10, "10K")
    cfg = normalizar_config(futura)
    nuevo, _ = plan_vivo.quitar_meta_en_plan(futura, None, cfg, cfg["metas"][0]["id"], date(2026, 11, 25))
    assert normalizar_config(nuevo)["carreras_def"] == []   # una meta futura que se quita no deja carrera
