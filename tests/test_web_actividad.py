"""E5: formulario de actividad a mano (rutas, permisos, CSRF, validación, caché, coach)."""
import re
import json
from datetime import date, datetime, timezone

from web import calculo, manual, plan_vivo
from web.modelos import ActividadManual, Coach, Usuario
from ayudas import datos, enviar, HOY as AHORA, listo

HOY = date(2026, 11, 25)   # el reloj de `listo`


def filas(web_ctx, uid):
    with web_ctx.sesiones() as db:
        return [(f.id, f.tipo, f.distancia_m, f.duracion_s, f.esfuerzo, f.fc_prom, f.nota, f.fecha)
                for f in manual.de_persona(db, uid)]


def test_crear_editar_y_borrar(web_ctx):
    uid, cl = listo(web_ctx)
    r = cl.get("/actividad/nueva")
    assert r.status_code == 200 and 'value="correr" data-unidad="km" checked' in r.text and "2026-11-25" in r.text
    r = enviar(cl, "/actividad/nueva", datos(esfuerzo="6", fc_prom="150", nota="rica"))
    assert r.status_code == 303 and r.headers["location"] == "/#hoy"
    [(aid, tipo, dist, dur, esf, fc, nota, fecha)] = filas(web_ctx, uid)
    assert (tipo, dist, dur, esf, fc, nota, fecha) == ("correr", 5000, 1800, 6, 150, "rica", date(2026, 11, 24))
    r = cl.get(f"/actividad/{aid}")
    assert r.status_code == 200 and "6:00" in r.text and 'value="30:00"' in r.text   # ritmo calculado en Python
    r = enviar(cl, f"/actividad/{aid}", datos(tipo="natacion", distancia="800", tiempo="20:00"))
    assert r.status_code == 303
    assert filas(web_ctx, uid)[0][1:4] == ("natacion", 800, 1200)
    assert "2:30" in cl.get(f"/actividad/{aid}").text   # por 100 m
    r = enviar(cl, f"/actividad/{aid}/borrar", {}, ir=f"/actividad/{aid}")
    assert r.status_code == 303 and r.headers["location"] == "/#hoy" and filas(web_ctx, uid) == []


def test_query_tipo_y_fecha_y_otra_con_lista(web_ctx):
    uid, cl = listo(web_ctx)
    r = cl.get("/actividad/nueva?tipo=caminar&fecha=2026-11-20")
    assert 'value="caminar" data-unidad="km" checked' in r.text and "2026-11-20" in r.text
    enviar(cl, "/actividad/nueva", datos(tipo="otra", otro="yoga", distancia="", tiempo="1:00:00"))
    assert filas(web_ctx, uid)[0][1:4] == ("yoga", None, 3600)
    assert 'value="otra" data-unidad="lista" checked' in cl.get(f"/actividad/{filas(web_ctx, uid)[0][0]}").text


def test_errores_400_con_valores_puestos(web_ctx):
    uid, cl = listo(web_ctx)
    for campos, clave in [({"fecha": "2026-11-26"}, "La fecha no puede ser futura"), ({"tiempo": "99:99"}, "El tiempo no es válido"),
                          ({"distancia": ""}, "Escribe la distancia")]:
        r = enviar(cl, "/actividad/nueva", datos(nota="conservada", **campos), ir="/actividad/nueva")
        assert r.status_code == 400 and clave in r.text and "conservada" in r.text
    assert filas(web_ctx, uid) == []


def test_csrf_obligatorio(web_ctx):
    uid, cl = listo(web_ctx)
    assert cl.post("/actividad/nueva", data=datos(), follow_redirects=False).status_code == 403
    assert cl.post("/actividad/nueva", data={"csrf": "malo", **datos()}, follow_redirects=False).status_code == 403
    enviar(cl, "/actividad/nueva", datos())
    aid = filas(web_ctx, uid)[0][0]
    assert cl.post(f"/actividad/{aid}/borrar", data={}, follow_redirects=False).status_code == 403
    assert cl.post(f"/actividad/{aid}", data=datos(), follow_redirects=False).status_code == 403
    assert len(filas(web_ctx, uid)) == 1


def test_otra_persona_404_y_sin_sesion_a_entrar(web_ctx):
    uid, cl = listo(web_ctx)
    enviar(cl, "/actividad/nueva", datos())
    aid = filas(web_ctx, uid)[0][0]
    uid2, cl2 = listo(web_ctx, "b@x.com")
    assert cl2.get(f"/actividad/{aid}").status_code == 404
    assert enviar(cl2, f"/actividad/{aid}", datos(), ir="/actividad/nueva").status_code == 404
    assert enviar(cl2, f"/actividad/{aid}/borrar", {}, ir="/actividad/nueva").status_code == 404
    assert cl2.get(f"/a/{uid}/actividad/nueva").status_code == 404   # sin ser su coach
    assert cl2.get("/actividad/99999").status_code == 404
    assert len(filas(web_ctx, uid)) == 1
    anonimo = web_ctx.cliente()
    assert anonimo.get("/actividad/nueva", follow_redirects=False).headers["location"] == "/entrar"


def test_coach_con_permiso_si_y_sin_permiso_no(web_ctx):
    uid_a, _ = listo(web_ctx)
    uid_c, cl_c = listo(web_ctx, "coach@x.com")
    assert cl_c.get(f"/a/{uid_a}/actividad/nueva").status_code == 404
    with web_ctx.sesiones() as db:
        db.add(Coach(atleta_id=uid_a, coach_id=uid_c))
        db.commit()
    r = enviar(cl_c, f"/a/{uid_a}/actividad/nueva", datos(), ir=f"/a/{uid_a}/actividad/nueva")
    assert r.status_code == 303 and r.headers["location"] == f"/a/{uid_a}/#hoy"
    [(aid, *_)] = filas(web_ctx, uid_a)
    assert filas(web_ctx, uid_c) == []
    assert enviar(cl_c, f"/a/{uid_a}/actividad/{aid}", datos(tiempo="40:00"), ir=f"/a/{uid_a}/actividad/{aid}").status_code == 303
    assert filas(web_ctx, uid_a)[0][3] == 2400
    # la actividad del atleta no se abre con el id del coach (ni al revés)
    assert cl_c.get(f"/actividad/{aid}").status_code == 404
    r = enviar(cl_c, f"/a/{uid_a}/actividad/{aid}/borrar", {}, ir=f"/a/{uid_a}/actividad/{aid}")
    assert r.status_code == 303 and filas(web_ctx, uid_a) == []


def test_guardar_invalida_la_cache_y_la_nota_no_sale(web_ctx):
    uid, cl = listo(web_ctx)
    with web_ctx.sesiones() as db:
        antes = calculo.calcular(db, db.get(Usuario, uid), ahora_utc=AHORA)
    enviar(cl, "/actividad/nueva", datos(nota="NOTA-SECRETA-77"))
    with web_ctx.sesiones() as db:
        despues = calculo.calcular(db, db.get(Usuario, uid), ahora_utc=AHORA)   # misma hora: solo la huella pudo cambiar el resultado
    assert antes != despues and "NOTA-SECRETA-77" not in json.dumps(despues, ensure_ascii=False)
    sem = despues["semanas_hoy"][despues["semana_hoy_idx"]]
    assert next(d for d in sem["dias"] if d["fecha"] == "2026-11-24")["corrida"]
    aid = filas(web_ctx, uid)[0][0]
    enviar(cl, f"/actividad/{aid}", datos(tiempo="45:00"))
    with web_ctx.sesiones() as db:
        otra = calculo.calcular(db, db.get(Usuario, uid), ahora_utc=AHORA)
    assert otra != despues


def test_actividad_de_hoy_a_las_8_ya_cuenta(web_ctx):
    """a_actividad pone la hora a mediodía; a las 8:00 locales no debe verse como futura."""
    uid, cl = listo(web_ctx)
    madrugada = datetime(2026, 11, 25, 14, 0, tzinfo=timezone.utc)   # 8:00 en Mérida
    with web_ctx.sesiones() as db:
        db.add(ActividadManual(usuario_id=uid, fecha=date(2026, 11, 25), tipo="correr", distancia_m=5000, duracion_s=1800))
        db.commit()
        salida = calculo.calcular(db, db.get(Usuario, uid), ahora_utc=madrugada)
        u = db.get(Usuario, uid)
        u.sin_plan, u.repo_id = True, 1   # la tarjeta del grupo («semana libre») tampoco la trata como futura
        db.commit()
        libre = calculo.calcular(db, u, ahora_utc=madrugada)["semana_libre"]
    assert libre["km"] == 5.0 and any(d["actividades"] for d in libre["dias"] if not d["futuro"])
    sem = salida["semanas_hoy"][salida["semana_hoy_idx"]]
    hoy = next(d for d in sem["dias"] if d["fecha"] == "2026-11-25")
    assert hoy["corrida"] and hoy["corrida"]["minutos"] == 30


def _fila_del_dia(salida, fecha):
    sem = salida["semanas_hoy"][salida["semana_hoy_idx"]]
    return next(d for d in sem["dias"] if d["fecha"] == fecha)["actividades"]


def test_e6_marca_liga_y_ritmo_en_el_sitio(web_ctx):
    uid, cl = listo(web_ctx)
    enviar(cl, "/actividad/nueva", datos(nota="NOTA-SECRETA-77", esfuerzo="6"))
    aid = filas(web_ctx, uid)[0][0]
    with web_ctx.sesiones() as db:
        salida = calculo.calcular(db, db.get(Usuario, uid), ahora_utc=AHORA)
    [fila] = _fila_del_dia(salida, "2026-11-24")
    assert fila["manual"] is True and fila["id"] == f"m{aid}" and fila["rpe"] == 6
    assert salida["ui"]["editar_manual"] == {f"m{aid}": f"/actividad/{aid}"}
    assert fila["detalle"]["ritmo_s"] == 360 and fila["detalle"]["zonas"] is None   # 30:00 en 5 km = 6:00/km
    assert "NOTA-SECRETA-77" not in json.dumps(salida, ensure_ascii=False)
    from dashboard import validar
    assert validar.problemas(salida) == []
    malo = {**salida, "ui": {**salida["ui"], "editar_manual": {"m1": "https://x.com/a"}}}
    assert any("editar_manual" in p for p in validar.problemas(malo))


def test_e6_coach_sin_permiso_no_recibe_liga_y_con_permiso_con_prefijo(web_ctx):
    uid, cl = listo(web_ctx)
    enviar(cl, "/actividad/nueva", datos())
    aid = filas(web_ctx, uid)[0][0]
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        assert calculo.calcular(db, u, ahora_utc=AHORA, pref=f"/a/{uid}", editable=False)["ui"]["editar_manual"] == {}
        con = calculo.calcular(db, u, ahora_utc=AHORA, pref=f"/a/{uid}", editable=True)["ui"]["editar_manual"]
    assert con == {f"m{aid}": f"/a/{uid}/actividad/{aid}"}


def test_e6_una_de_garmin_no_lleva_marca():
    from datetime import date as d
    from dashboard import build
    garmin = {"id": 99, "startTimeLocal": "2026-11-24T07:00:00", "duration": 1800, "distance": 5000,
              "activityType": {"typeKey": "running"}, "averageHR": 150}
    from dashboard import ajustes
    cfg = ajustes.config_por_defecto()
    filas_ = build.actividades_del_dia(d(2026, 11, 24), [garmin], cfg)
    assert filas_ and "manual" not in filas_[0] and "id" not in filas_[0]


# --- S2: elegir la sesión de una corrida a mano
def _semana_de(web_ctx, uid, fecha):
    """(sesiones de la semana del plan de `fecha`, opciones de la persona) como los ve el formulario."""
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        cfg = plan_vivo.con_pausas(calculo.config_de(db, u), HOY)
        n = manual.mt_semana.semana_del_plan(fecha, cfg)
        plan = calculo.plan_de(db, u)
        return next(w for w in plan["weeks"] if w["n"] == n)["sessions"]


def test_opciones_sesion_puras(web_ctx):
    uid, _ = listo(web_ctx)
    with web_ctx.sesiones() as db:
        u = db.get(Usuario, uid)
        cfg = plan_vivo.con_pausas(calculo.config_de(db, u), HOY)
        plan = calculo.plan_de(db, u)
    n = manual.mt_semana.semana_del_plan(date(2026, 11, 25), cfg)
    plan = {"weeks": [{"n": n, "sessions": [{"id": "a", "name": "Z2 #1", "minutes": 20}, {"id": "b", "name": "Z2 #2", "minutes": 25},
                                           {"id": "c", "name": "Larga", "minutes": 50}]}]}
    assert [o[0] for o in manual.opciones_sesion(plan, cfg, date(2026, 11, 25), 27)] == ["a", "b"]
    assert manual.opciones_sesion(plan, cfg, date(2026, 11, 25), None) == []
    assert manual.opciones_sesion(plan, cfg, date(2020, 1, 1), 27) == []   # fuera del plan


def test_s2_formulario_json_y_guardar(web_ctx):
    uid, cl = listo(web_ctx)
    ses = _semana_de(web_ctx, uid, date(2026, 11, 24))
    mayor = max(ses, key=lambda s: s["minutes"])
    minutos = mayor["minutes"]
    r = cl.get(f"/actividad/sesiones?fecha=2026-11-24&minutos={minutos}")
    assert r.status_code == 200
    ids = [x["id"] for x in r.json()["sesiones"]]
    assert mayor["id"] in ids and set(ids) == {s["id"] for s in ses if s["minutes"] <= minutos + 2}
    assert cl.get("/actividad/sesiones?fecha=mal&minutos=x").json() == {"sesiones": []}
    assert cl.get("/actividad/sesiones?fecha=2026-11-24&minutos=0").json() == {"sesiones": []}
    # la pantalla trae el selector (también sin JS) con las opciones del servidor
    html = cl.get("/actividad/nueva?fecha=2026-11-24").text
    assert 'name="sesion"' in html and "Que la app decida" in html
    # guardar con sesión; sin ella queda en None
    r = enviar(cl, "/actividad/nueva", datos(tiempo=f"{minutos}:00", sesion=mayor["id"]))
    assert r.status_code == 303
    with web_ctx.sesiones() as db:
        [f] = manual.de_persona(db, uid)
        assert f.sesion == mayor["id"] and manual.a_actividad(f)["sesion_elegida"] == mayor["id"]
        aid = f.id
    assert f'value="{mayor["id"]}" selected' in cl.get(f"/actividad/{aid}").text
    enviar(cl, f"/actividad/{aid}", datos(tiempo=f"{minutos}:00", sesion=""))
    with web_ctx.sesiones() as db:
        f = manual.de_persona(db, uid)[0]
        assert f.sesion is None and "sesion_elegida" not in manual.a_actividad(f)


def test_s2_sesion_invalida_y_no_correr(web_ctx):
    uid, cl = listo(web_ctx)
    r = enviar(cl, "/actividad/nueva", datos(sesion="no_existe"))
    assert r.status_code == 400 and "web.manual.err.sesion" not in r.text and filas(web_ctx, uid) == []
    ses = max(_semana_de(web_ctx, uid, date(2026, 11, 24)), key=lambda s: s["minutes"])
    # una sesión más larga que lo corrido no se acepta
    r = enviar(cl, "/actividad/nueva", datos(tiempo="5:00", sesion=ses["id"]))
    assert r.status_code == 400 and filas(web_ctx, uid) == []
    # caminar: la sesión se descarta
    r = enviar(cl, "/actividad/nueva", datos(tipo="caminar", sesion=ses["id"]))
    assert r.status_code == 303
    with web_ctx.sesiones() as db:
        assert manual.de_persona(db, uid)[0].sesion is None


def test_s2_json_permisos(web_ctx):
    uid, cl = listo(web_ctx)
    uid2, cl2 = listo(web_ctx, "b@x.com")
    assert cl2.get(f"/a/{uid}/actividad/sesiones?fecha=2026-11-24&minutos=30").status_code == 404
    assert web_ctx.cliente().get("/actividad/sesiones?fecha=2026-11-24&minutos=30", follow_redirects=False).headers["location"] == "/entrar"
    with web_ctx.sesiones() as db:
        db.add(Coach(atleta_id=uid, coach_id=uid2))
        db.commit()
    assert cl2.get(f"/a/{uid}/actividad/sesiones?fecha=2026-11-24&minutos=30").status_code == 200


def test_editing_the_typo_walk_updates_that_row_and_never_adds_one(web_ctx):
    """Simulation round 3: she had logged 5.2 km and then, by typo, 52 km in 62 min; the typo is refused (hard stop), so only the honest
    walk exists; a possible-but-unusual edit of the honest row updates it in place, with the same id."""
    uid, cl = listo(web_ctx)
    enviar(cl, "/actividad/nueva", datos(tipo="caminar", distancia="5.2", tiempo="1:02:00"))
    r = enviar(cl, "/actividad/nueva", datos(tipo="caminar", distancia="52", tiempo="1:02:00"))
    assert r.status_code == 400 and "52 km en 1 h 02 min: ese ritmo parece un error de dedo" in r.text and 'name="confirmar"' not in r.text
    antes = filas(web_ctx, uid)
    assert [f[2] for f in antes] == [5200]
    r = enviar(cl, f"/actividad/{antes[0][0]}", datos(tipo="caminar", distancia="52", tiempo="1:02:00"))   # same rule on edit
    assert r.status_code == 400 and "ese ritmo parece un error de dedo" in r.text and filas(web_ctx, uid) == antes
    r = enviar(cl, f"/actividad/{antes[0][0]}", datos(tipo="caminar", distancia="5.3", tiempo="1:02:00"))
    assert r.status_code == 303
    assert [(f[0], f[2]) for f in filas(web_ctx, uid)] == [(antes[0][0], 5300)]


def test_impossible_values_are_a_hard_stop_and_unusual_ones_ask_with_the_pace(web_ctx):
    """J: two levels. Impossible (walk < 3:30/km, run < 2:30/km, > 300 km) is refused with the pace named and the values kept, with no
    confirm step; unusual-but-possible (walk 3:30–4:00/km) asks «¿Seguro?» naming the pace; normal paces pass."""
    uid, cl = listo(web_ctx)
    r = enviar(cl, "/actividad/nueva", datos(tipo="correr", distancia="10", tiempo="20:00"))
    assert r.status_code == 400 and "10 km en 20 min: ese ritmo parece un error de dedo" in r.text and 'value="10"' in r.text and 'name="confirmar"' not in r.text
    r = enviar(cl, "/actividad/nueva", datos(tipo="caminar", distancia="350", tiempo="24:00:00"))
    assert r.status_code == 400 and "350 km" in r.text
    assert filas(web_ctx, uid) == []
    r = enviar(cl, "/actividad/nueva", datos(tipo="caminar", distancia="10", tiempo="37:30"))   # 3:45/km: unusual
    assert r.status_code == 200 and "Eso sería 3:45 por km caminando. ¿Seguro?" in r.text and filas(web_ctx, uid) == []
    assert enviar(cl, "/actividad/nueva", datos(tipo="correr", distancia="10", tiempo="40:00")).status_code == 303
    assert enviar(cl, "/actividad/nueva", datos(tipo="caminar", distancia="5.2", tiempo="1:02:00")).status_code == 303
    assert enviar(cl, "/actividad/nueva", datos(tipo="caminar", distancia="1", tiempo="30:00")).status_code == 303   # slow is never blocked


def test_impossible_pace_is_said_per_mile_for_imperial_accounts():
    from web import manual
    datos_ = {"tipo": "caminar", "distancia_m": 52000, "duracion_s": 3720}
    assert manual.imposible(datos_, "km")["ritmo"] == "1:12"
    r = manual.imposible(datos_, "mi")
    assert r["unidad"] == "mi" and r["km"] == "32.3" and r["ritmo"] == "1:55"


def test_unusual_pace_asks_once_for_new_and_edited(web_ctx):
    """J: a walk at 3:45/km asks «¿Seguro?» naming the pace, for a new activity and for an edit; the confirmation is tied to the values."""
    uid, cl = listo(web_ctx)
    r = enviar(cl, "/actividad/nueva", datos(tipo="caminar", distancia="10", tiempo="37:30"))
    assert r.status_code == 200 and "Eso sería 3:45 por km caminando. ¿Seguro?" in r.text and filas(web_ctx, uid) == []
    firma = re.search(r'name="confirmar" value="([^"]+)"', r.text).group(1)
    assert enviar(cl, "/actividad/nueva", datos(tipo="caminar", distancia="10", tiempo="37:30", confirmar=firma)).status_code == 303
    aid = filas(web_ctx, uid)[0][0]
    r = enviar(cl, f"/actividad/{aid}", datos(tipo="caminar", distancia="11", tiempo="41:00", confirmar=firma))   # other values: asks again
    assert r.status_code == 200 and "¿Seguro?" in r.text and filas(web_ctx, uid)[0][2] == 10000
    assert enviar(cl, f"/actividad/{aid}", datos(tipo="caminar", distancia="5", tiempo="1:00:00")).status_code == 303
    assert len(filas(web_ctx, uid)) == 1


def test_delete_asks_with_the_site_dialog_not_the_native_confirm(web_ctx):
    """K: no native confirm()/alert() anywhere in the site or the server pages; the delete form loads the dialog script with its texts."""
    from pathlib import Path
    raiz = Path(__file__).resolve().parent.parent
    for carpeta, patron in (("site", "*.js"), ("web/estaticos", "*.js")):
        for ruta in (raiz / carpeta).glob(patron):
            codigo = ruta.read_text(encoding="utf-8")
            assert not re.search(r"(?<![\w.])(confirm|alert)\(", codigo), ruta.name
    for ruta in (raiz / "web" / "plantillas").glob("*.html"):
        assert not re.search(r"(?<![\w.])(confirm|alert)\(", ruta.read_text(encoding="utf-8")), ruta.name
    uid, cl = listo(web_ctx)
    enviar(cl, "/actividad/nueva", datos())
    aid = filas(web_ctx, uid)[0][0]
    t = cl.get(f"/actividad/{aid}").text
    assert 'data-confirmar="' in t and 'data-si="Sí, continuar"' in t and 'data-no="Cancelar"' in t
    assert "showModal" in (raiz / "web" / "estaticos" / "confirmar.js").read_text(encoding="utf-8")


def test_same_activity_twice_asks_once_on_the_general_form_and_edits_do_not_ask(web_ctx):
    import re
    uid, cl = listo(web_ctx)
    assert enviar(cl, "/actividad/nueva", datos(tipo="correr", distancia="5", tiempo="30:00")).status_code == 303
    r = enviar(cl, "/actividad/nueva", datos(tipo="correr", distancia="5", tiempo="30:00"))
    assert r.status_code == 200 and "Ya anotaste una igual" in r.text and len(filas(web_ctx, uid)) == 1
    firma = re.search(r'name="confirmar_igual" value="([^"]+)"', r.text).group(1)
    assert enviar(cl, "/actividad/nueva", datos(tipo="correr", distancia="5", tiempo="30:00", confirmar_igual=firma)).status_code == 303
    assert len(filas(web_ctx, uid)) == 2
    primera = filas(web_ctx, uid)[0][0]
    assert enviar(cl, f"/actividad/{primera}", datos(tipo="correr", distancia="5", tiempo="30:00")).status_code == 303   # editing never asks


def test_far_above_usual_manual_entry_asks_before_saving(web_ctx):
    """Sim6 B2 #6: «90 km en 12:00:00» is possible (8 min/km) but far above what the person logs: ask once. No history: over 60 km;
    with history: over 30 km and over 3x the longest of the last 8 weeks."""
    uid, cl = listo(web_ctx)
    assert enviar(cl, "/actividad/nueva", datos(tipo="correr", distancia="20", tiempo="2:40:00")).status_code == 303   # no history, under 60: fine
    r = enviar(cl, "/actividad/nueva", datos(tipo="correr", distancia="90", tiempo="12:00:00", fecha="2026-11-23"))
    assert r.status_code == 200 and "mucho más de lo que sueles anotar" in r.text and len(filas(web_ctx, uid)) == 1   # 90 > 30 and 90 > 3 x 20
    firma = re.search(r'name="confirmar" value="([^"]+)"', r.text).group(1)
    assert enviar(cl, "/actividad/nueva", datos(tipo="correr", distancia="90", tiempo="12:00:00", fecha="2026-11-23", confirmar=firma)).status_code == 303
    uid2, cl2 = listo(web_ctx, "b@x.com")
    assert enviar(cl2, "/actividad/nueva", datos(tipo="correr", distancia="90", tiempo="12:00:00")).status_code == 200   # no history: over 60 asks
    assert enviar(cl2, "/actividad/nueva", datos(tipo="correr", distancia="10", tiempo="1:00:00")).status_code == 303
    r = enviar(cl2, "/actividad/nueva", datos(tipo="correr", distancia="35", tiempo="4:30:00", fecha="2026-11-23"))
    assert r.status_code == 200 and "mucho más" in r.text   # 35 > 30 and 35 > 3 x 10
    assert enviar(cl2, "/actividad/nueva", datos(tipo="correr", distancia="29", tiempo="3:30:00", fecha="2026-11-23")).status_code == 303   # under 30


def test_form_opens_on_the_type_of_the_last_manual_activity(web_ctx):
    uid, cl = listo(web_ctx)
    assert 'value="correr" data-unidad="km" checked' in cl.get("/actividad/nueva").text   # no history: Correr
    r = enviar(cl, "/actividad/nueva", datos(tipo="caminar", distancia="3", tiempo="40:00"))
    assert r.status_code == 303
    assert 'value="caminar" data-unidad="km" checked' in cl.get("/actividad/nueva").text
    assert 'value="correr" data-unidad="km" checked' in cl.get("/actividad/nueva?tipo=correr").text   # an explicit type wins
