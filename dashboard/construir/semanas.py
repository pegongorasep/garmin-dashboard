"""Semanas del plan y de la vista: marcas, asignación, tarjetas de semana, resumen y retomar."""
from dashboard import i18n, plan_i18n, semanal
from dashboard.metricas import carga as mt_carga, carreras as mt_carreras, comun as mt_comun, larga as mt_larga, semana as mt_semana
from dashboard.i18n import tt
from datetime import date, datetime, time, timedelta
from dashboard.construir.actividades import actividades_del_dia, corrida_de_sesion, corrida_plana, historial_corridas, otras_del_dia
from dashboard.construir.comun import _total_semanas, light_on, monday, plan_terminado, r1, semana_en, week_assignment
from dashboard.construir.progreso import build_days
from dashboard.construir.sesiones import convert_week
from dashboard.construir.ui import texto_inicio_plan


MARCAS_SEMANA = ("carrera", "viaje", "enfermedad", "lesion", "prueba")   # por prioridad: la primera que aplica es el ícono de la esquina


def marca_semana(w: dict, ini: date | None, config: dict):
    """La marca principal de la semana (la de mayor prioridad) o None; ver `marcas_semana`."""
    return next(iter(marcas_semana(w, ini, config)), None)


def marcas_semana(w: dict, ini: date | None, config: dict) -> list:
    """Evento de una semana del plan para el ícono del cuadrito (carrera, viaje, enfermedad, lesión, prueba) o None. Sale de
    las fechas de `config` (metas, eventos) contra la semana `ini` (lunes), de `w["evento"]` (plan vivo) y de una sesión de prueba."""
    hay = {"carrera" if w.get("evento") == "carrera" else "", "viaje" if w.get("evento") in ("viaje", "viaje_igual") else "",
           "prueba" if any(s.get("tipo") == "prueba" for s in w["sessions"]) else ""}
    if ini is not None:
        fin = ini + timedelta(days=6)
        cae = lambda desde, hasta: date.fromisoformat(str(desde)) <= fin and date.fromisoformat(str(hasta or desde)) >= ini
        hay |= {"carrera" for x in config.get("metas") or [] if cae(x["fecha"], x["fecha"])}
        hay |= {e["tipo"] for e in config.get("eventos") or []
                if e["tipo"] in ("viaje", "enfermedad", "lesion") and cae(e["desde"], e["hasta"])}
    return [x for x in MARCAS_SEMANA if x in hay]


def detalle_marcas(w: dict, ini: date | None, config: dict, marcas: list) -> dict:
    """Para la burbuja de cada ícono: {tipo: {"d": desde, "h": hasta}} (ISO; `n` = nombre de la sesión de prueba). Solo fechas
    de la config o de la semana: nada de nombres de actividades de Garmin."""
    fin = ini + timedelta(days=6) if ini else None
    out = {}
    for tipo in marcas:
        d, h = (ini.isoformat(), fin.isoformat()) if ini else (None, None)
        if ini:
            cae = lambda a, b: date.fromisoformat(str(a)) <= fin and date.fromisoformat(str(b or a)) >= ini
            if tipo == "carrera":
                f = next((str(x["fecha"]) for x in config.get("metas") or [] if cae(x["fecha"], x["fecha"])), None)
                d, h = (f, f) if f else (d, h)
            elif tipo in ("viaje", "enfermedad", "lesion"):
                ev = next((e for e in config.get("eventos") or [] if e["tipo"] == tipo and cae(e["desde"], e["hasta"])), None)
                d, h = (str(ev["desde"]), str(ev["hasta"] or ev["desde"])) if ev else (d, h)
        item = {"d": d, "h": h} if d else {}
        if tipo == "prueba":
            nombre = next((s.get("name") for s in w["sessions"] if s.get("tipo") == "prueba"), None)
            if nombre:
                item["n"] = plan_i18n.nombre(nombre)
        out[tipo] = item
    return out


def _cuadro(w: dict, ini, zonas: list, hoy: date, *, por_inicio: dict, config: dict, ritmo) -> dict:
    """El cuadro de una semana del plan puesta en el lunes `ini` (None = no le toca fecha): sesiones, marcas, avance y estados."""
    cw = convert_week(w, zonas)
    marca = marca_semana(w, ini, config)
    if marca:
        cw["marca"] = marca
        todas = marcas_semana(w, ini, config)
        cw["marcas_det"] = detalle_marcas(w, ini, config, todas)   # fechas para la burbuja de cada ícono
        if len(todas) > 1:
            cw["marcas"] = todas   # dos eventos en la semana: la página muestra los dos íconos, en este orden
    if ini is not None and ini <= monday(hoy):
        sem = por_inicio[ini.isoformat()]
        cw["progreso"] = {"hechas": sem["plan"]["hechas"], "total": sem["plan"]["total"], "pct": sem["plan"]["pct"]}
        cw["minutos"], cw["km"] = sem["stats"]["minutos"], sem["stats"]["km"]   # lo hecho de la semana (volumen), en las dos unidades
        if ini < monday(hoy):
            cw["cumplimiento"] = semanal.cumplimiento(cw["progreso"]["hechas"], cw["progreso"]["total"])
            # pasada: lo que no se hizo es «no_hecha» (la actual lleva el suyo en plan.estado_sesiones)
            cw["estados"] = [{"id": e["id"], "estado": e["estado"], "ajustada": e["ajustada"]} for e in sem["sesiones"]]
    if "estados" not in cw and (ini is None or ini > monday(hoy)):
        cw["estados"] = [{"id": s["id"], "estado": "pendiente", "ajustada": False} for s in w["sessions"]]   # futura
    cw["plan_min"] = semanal.minutos_plan(w)   # el objetivo del plan solo existe en minutos
    if ini is None or ini >= monday(hoy):   # km estimados (minutos ÷ ritmo fácil, o el del nivel) de la semana actual y las futuras
        cw["plan_km"] = semanal.volumen_plan(cw["plan_min"], "km", ritmo) if ini is None or ini > monday(hoy) else None
        for ses in cw["sessions"]:
            ses["km_est"] = semanal.volumen_plan(ses.get("minutes"), "km", ritmo)
    return cw


def semanas_plan(plan: dict, zonas: list, hoy: date, semanas_hoy: list, config: dict, ritmo=None) -> list:
    ritmo = semanal.ritmo_o_nivel(ritmo, (plan.get("meta") or {}).get("nivel"))
    """Las semanas del plan para el Plan: `etiqueta` (carga/descarga), `marca` (evento del ícono) y `progreso`
    {hechas, total} de las pasadas y la actual (lo que dice estado_sesiones; las futuras no traen la clave) y `cumplimiento`
    (solo las pasadas: completa, casi o baja) y `estados` [{id, estado, ajustada}] de cada sesión (pasadas: hecha/incompleta/no_hecha;
    futuras: pendiente; la semana actual usa plan.estado_sesiones). El avance sale de `semanas_hoy` (build_semana): un solo conteo."""
    por_inicio = {s["inicio"]: s for s in semanas_hoy}
    inicio = date.fromisoformat(config["plan_start"])
    sec = mt_semana.secuencia_de(config)
    lunes = {}
    for i, n in enumerate(sec):
        if n is not None and (n not in lunes or monday(inicio) + timedelta(weeks=i) <= monday(hoy)):
            lunes[n] = monday(inicio) + timedelta(weeks=i)   # una semana repetida: la última que ya empezó
    gastadas = _semanas_gastadas_por_pausa(config)
    return [{**_cuadro(w, lunes.get(w["n"]), zonas, hoy, por_inicio=por_inicio, config=config, ritmo=ritmo),
             **({"pausada": True} if w["n"] in gastadas and w["n"] not in lunes else {})} for w in plan["weeks"]]


def _semanas_gastadas_por_pausa(config: dict) -> set:
    """Con carrera con fecha (`pausas_ancladas`) una pausa gasta la semana del plan que tocaba: sus números (el sitio las marca «pausada»)."""
    if not config.get("pausas_ancladas"):
        return set()
    sin_pausas = mt_semana.secuencia_de({**config, "pausas": []})
    inicio = date.fromisoformat(config["plan_start"])
    idx = {(date.fromisoformat(str(p)) - inicio).days // 7 for p in config.get("pausas", [])}
    return {sin_pausas[i] for i in idx if 0 <= i < len(sin_pausas) and sin_pausas[i] is not None}


def calendario_plan(plan: dict, zonas: list, hoy: date, semanas_hoy: list, config: dict, ritmo=None):
    """(cuadros, título) de `plan.calendario`: un cuadro por semana real, en orden de fecha, con el avance, las marcas y las sesiones de
    SUS fechas (`inicio`, `repetida` = ya se había vivido su número, `actual`, `pasada` = una vuelta posterior ya empezó, `editable`).
    Las semanas en pausa no llevan cuadro; las que un plan de carrera quitó van en su lugar con `quitada`. None si la secuencia es
    1..N (solo pausas o nada que repetir): ahí `plan.semanas` ya lo dice todo."""
    if not plan.get("weeks"):
        return None
    sec = mt_semana.secuencia_de({**config, "plan_semanas": len(plan["weeks"])})
    reales = [(i, n) for i, n in enumerate(sec) if n is not None]
    quitadas = [w for w in plan["weeks"] if w["n"] not in {n for _, n in reales}]
    if [n for _, n in reales] == list(range(1, len(reales) + 1)) and not quitadas:
        return None
    ritmo = semanal.ritmo_o_nivel(ritmo, (plan.get("meta") or {}).get("nivel"))
    por_inicio = {s["inicio"]: s for s in semanas_hoy}
    primero = monday(date.fromisoformat(config["plan_start"]))
    lunes_de = lambda i: primero + timedelta(weeks=i)   # noqa: E731
    out, vistas = [], set()
    for i, n in reales:
        ini = lunes_de(i)
        w = semana_en(plan, n, ini)
        if w is None:
            continue
        pasada = any(m == n and lunes_de(j) <= monday(hoy) for j, m in reales if j > i)   # otra vuelta de su número ya empezó
        out.append({**_cuadro(w, ini, zonas, hoy, por_inicio=por_inicio, config=config, ritmo=ritmo), "inicio": ini.isoformat(), "repetida": n in vistas,
                    "actual": ini == monday(hoy), "pasada": pasada, "editable": not pasada})
        vistas.add(n)
    for q in sorted(quitadas, key=lambda w: w["n"]):   # en su lugar: tras la última semana de número menor
        c = convert_week(q, zonas)
        lugar = max((k for k, x in enumerate(out) if x["n"] < q["n"]), default=-1) + 1
        out.insert(lugar, {**{k: c[k] for k in ("n", "block", "kind", "etiqueta")}, "quitada": True, "sessions": []})
    reps, quit_ = sum(1 for x in out if x.get("repetida")), len(quitadas)
    partes = [tt("motor.cal.semanas", n=len(out) - quit_)]
    for cuenta, clave in ((reps, "repetida"), (quit_, "quitada")):
        if cuenta:
            partes.append(tt(f"motor.cal.{clave}.{'uno' if cuenta == 1 else 'otras'}", n=cuenta))
    return out, " · ".join(partes)


# --- bloques del JSON ---

def signals_list(sigs: dict) -> list:
    return [{"id": k, "estado": s["estado"], "valor": s["valor"],
             "referencia": s["referencia"], "texto": s["texto"]} for k, s in sigs.items()]


def day_type(day: date, hoy: date, acts: list, config: dict) -> str:
    tipos = {mt_comun.classify(a, config) for a in acts if mt_comun.day_of(a) == day}
    for c in config["categorias"]:
        if c["id"] in tipos:
            return c["id"]
    if "run" in tipos:
        return "corrida"
    if day > hoy:
        return "futuro"
    return "descanso" if day < hoy else "hoy"


def build_week(hoy: date, data: dict, config: dict, estado: list, plan: dict) -> dict:
    ini, acts = monday(hoy), data["activities"]
    dias = []
    for i in range(7):
        d = ini + timedelta(days=i)
        luz = light_on(d, data, config)["color"] if d <= hoy else None
        dias.append({"fecha": d.isoformat(), "dia_semana": i18n.csv("motor.dias_cortos")[i],
                     "tipo": day_type(d, hoy, acts, config), "luz": luz})
    r = semanal.resumen_semana(ini, hoy, data, config)
    previas = semanal.resumen_semana(ini - timedelta(days=7), ini - timedelta(days=1), data, config)
    n = mt_semana.semana_del_plan(hoy, config)
    semana = semana_en(plan, n, ini)
    c = semanal.conteo(estado)
    return {"dias": dias, "sesiones_total": c["total"], "hechas": c["hechas"], "incompletas": c["incompletas"],
            "minutos": r["minutos"], "km": r["km"], "min_trote": r["min_trote"], "min_camina": r["min_camina"],
            "pct_trote": r["pct_trote"], "plan_min": semanal.minutos_plan(semana),
            "anterior": {k: previas[k] for k in ("minutos", "km", "min_trote")}}


def dia_de_semana(d: date, hoy: date, runs: list, sesiones: list, data: dict, config: dict, acts=None) -> dict:
    """Un día del calendario: corrida más larga (con su sesión) y otras actividades registradas (futuro: vacío)."""
    del_dia = [a for a in runs if mt_comun.day_of(a) == d]
    corrida = None
    if del_dia:
        a = max(del_dia, key=lambda a: a["duration"])
        e = next((e for e in sesiones if e["fecha"] == d.isoformat() and e["minutos"] == a["duration"] / 60), None)
        carrera = mt_comun.carrera_de(a)
        pausada = bool(config.get("plan_start")) and mt_semana.en_pausa(d, config)   # a run during a paused week is not an «extra» session
        nombre = e["name"] if e else tt("motor.carrera") if carrera else tt("motor.en_pausa") if pausada else tt("motor.extra")   # la carrera objetivo nunca es «Extra»
        corrida = {"minutos": r1(a["duration"] / 60), "sesion_nombre": nombre,
                   "estado": e["estado"] if e else ("hecha" if carrera else "pausa" if pausada else "extra"), "carrera": carrera}
        corrida["icono"] = "medalla" if corrida["carrera"] else "correr"
    otras = otras_del_dia(d, data, config)
    return {"fecha": d.isoformat(), "dia_semana": i18n.csv("motor.dias_cortos")[d.weekday()],
            "luz": light_on(d, data, config)["color"] if d <= hoy else None,
            "corrida": corrida, "corridas_n": len(del_dia), "otras": otras,
            "actividades": actividades_del_dia(d, acts or [], config, sesiones, data["details"])}


def intensidad_semana(acts: list, ini: date, details: dict = None, config: dict = None) -> dict:
    """Minutos por zona (Z1–Z5, Z0 fuera) de corridas + actividades de la semana y % bajo / limbo / alto: la cuenta de 80/20.
    `sin_fc: True` (solo si aplica) = ninguna actividad de la semana trae FC: el sitio no pinta la tarjeta."""
    d = mt_carga.week_distribution(acts, ini, details, config)
    out = {"minutos": {z: r1(v) for z, v in d["minutos"].items()}, "bajo": r1(d["bajo"]), "limbo": r1(d["limbo"]),
           "alto": r1(d["alto"])}
    if not mt_carga.week_has_hr(acts, ini, details or {}):
        out["sin_fc"] = True
    return out


def build_semana_libre(hoy: date, data: dict, config: dict, lunes: date | None = None) -> dict:
    """«Tu semana» (modo sin plan): actividades por día, minutos y km contra el promedio de las 4 semanas anteriores,
    zonas, recuperación y racha de semanas activas. Nunca nombres, IDs ni GPS: solo tipo y minutos."""
    ini = lunes or monday(hoy)   # `lunes`: una semana anterior (sin recuperación: esa es de hoy)
    acts = data["activities"]

    def de_semana(i):
        a, b = i, i + timedelta(days=7)
        return [x for x in acts if mt_comun.classify(x, config) and a <= mt_comun.day_of(x) < b]

    def totales(i):
        r = semanal.resumen_semana(i, i + timedelta(days=6), data, config, todas=True)
        return r["minutos"], r["km"]
    esta = de_semana(ini)
    dias = []
    for i in range(7):
        d = ini + timedelta(days=i)
        items = actividades_del_dia(d, esta, config, details=data["details"])
        dias.append({"fecha": d.isoformat(), "dia_semana": i18n.csv("motor.dias_cortos")[i], "hoy": d == hoy,
                     "futuro": d > hoy, "actividades": items})
    prev = [totales(ini - timedelta(weeks=k)) for k in range(1, 5)]
    min_s, km_s = totales(ini)
    rec = next(iter(reversed(build_days(hoy, data))), {}) if lunes is None else {}
    recuperacion = {k: rec.get(k) for k in ("hrv_7d", "rhr_7d", "sueño_7d") if rec.get(k) is not None}
    racha = semanal.racha_semanas([], 0, hoy, data, config, libre=True)["semanas"]
    return {"inicio": ini.isoformat(), "fin": (ini + timedelta(days=6)).isoformat(),
            "dias": dias, "actividades": len(esta), "minutos": min_s, "km": km_s,
            "promedio_minutos": r1(sum(p[0] for p in prev) / 4), "promedio_km": r1(sum(p[1] for p in prev) / 4),
            "intensidad": intensidad_semana(data["activities"], ini, data["details"], config) if esta else None,
            "recuperacion": recuperacion or None, "racha_semanas": racha}


MAX_SEMANAS_LIBRES = 12


def build_semanas_libres(hoy: date, data: dict, config: dict) -> list:
    """«Tu semana» de las semanas anteriores (de la más vieja a esta; hasta 12, no antes de la primera actividad) para las flechas de Hoy sin plan."""
    ini = monday(hoy)
    dias = [mt_comun.day_of(x) for x in data["activities"] if mt_comun.classify(x, config)]
    atras = min(MAX_SEMANAS_LIBRES - 1, (ini - monday(min(dias))).days // 7) if dias else 0
    actual = build_semana_libre(hoy, data, config)
    return [build_semana_libre(hoy, data, config, ini - timedelta(weeks=k)) | {"racha_semanas": actual["racha_semanas"]}
            for k in range(atras, 0, -1)] + [actual]


def _aviso_sobre_plan(minutos, plan_min, config: dict) -> dict:
    """{aviso_carga} cuando los minutos pasan del plan por `plan_carga_alta` (130 % por defecto): tono tranquilo, sin alarma."""
    pct = semanal.pct(minutos, plan_min)
    if pct is None or pct < config.get("plan_carga_alta", 1.3) * 100:
        return {}
    return {"aviso_carga": tt("motor.aviso.sobre_plan", pct=round(pct))}


def build_semana(ini: date, hoy: date, data: dict, config: dict, plan: dict) -> dict:
    """Una semana calendario (lun–dom) de la vista Hoy: stats de todas las corridas, calendario, sesiones y extras."""
    fin = ini + timedelta(days=6)
    hasta = min(fin, hoy)
    n = mt_semana.semana_del_plan(ini, config)
    semana, estado = week_assignment(ini, data, config, plan, hasta=hasta)
    pasada = fin < hoy
    sesiones = [{**e, "estado": "no_hecha" if pasada and e["estado"] == "pendiente" else e["estado"],
                 "minutos": e["minutos"], "corrida": corrida_de_sesion(e, semana, data, config)} for e in estado]
    runs = sorted((a for a in data["activities"] if mt_comun.classify(a, config) == "run" and ini <= mt_comun.day_of(a) <= hasta),
                  key=lambda a: a["startTimeLocal"])
    for s in sesiones:   # una calidad que no se hizo con corridas en la semana: por qué (texto decidido aquí, el sitio solo lo pinta)
        if s["estado"] == "no_hecha" and s.get("tipo") == "calidad" and runs:
            s["nota"] = tt("motor.nota.calidad_suaves")
    sin_asignar = [(e["fecha"], e["minutos"]) for e in estado if e["fecha"]]
    extras = []
    for a in runs:
        clave = (mt_comun.day_of(a).isoformat(), a["duration"] / 60)
        if clave in sin_asignar:
            sin_asignar.remove(clave)
        else:
            extras.append({"fecha": clave[0], **corrida_plana(a, None, data, config)})
    acts = data["activities"]
    dias = [dia_de_semana(ini + timedelta(days=i), hoy, runs, sesiones, data, config, acts) for i in range(7)]
    for s in sesiones:
        s["minutos"] = r1(s["minutos"])
    previas = semanal.resumen_semana(ini - timedelta(days=7), ini - timedelta(days=1), data, config)
    c = semanal.conteo(sesiones)
    stats_s = semanal.resumen_semana(ini, hasta, data, config)
    return {"inicio": ini.isoformat(), "fin": fin.isoformat(), "n": n if semana else None,
            "kind": semana["kind"] if semana else None, "block": semana["block"] if semana else None,
            "estado": "pasada" if pasada else "actual" if ini <= hoy else "futura",
            "stats": stats_s,
            "plan": {"total": c["total"], "hechas": c["hechas"], "incompletas": c["incompletas"], "pct": semanal.pct(c["hechas"], c["total"]),
                     "plan_min": semanal.minutos_plan(semana),
                     "min_pct": semanal.pct(stats_s["minutos"], semanal.minutos_plan(semana)),
                     **_aviso_sobre_plan(stats_s["minutos"], semanal.minutos_plan(semana), config),
                     **({"faltan": mt_semana.faltan_texto(sesiones)} if not pasada and ini <= hoy and mt_semana.faltan_texto(sesiones) else {}),
                     **({"faltaron": mt_semana.faltaron_texto(sesiones)} if pasada and mt_semana.faltaron_texto(sesiones) else {})} if semana else None,
            "anterior": {k: previas[k] for k in ("minutos", "km", "min_trote")},
            "dias": dias, "sesiones": sesiones, "extras": extras,
            "intensidad": intensidad_semana(data["activities"], ini, data["details"], config)}


def resumen_semana_pasada(hoy: date, data: dict, config: dict, plan: dict, semanas_hoy: list = ()):
    """Resumen de la semana pasada (lun–dom antes de la de hoy) para Hoy, sin Claude: sesiones hechas, las mismas stats
    que Esta semana (corridas, minutos, km, % trote), la intensidad y una sugerencia por reglas. None si esa semana no tuvo corridas ni plan."""
    ini = monday(hoy) - timedelta(days=7)
    s = next((x for x in semanas_hoy if x["inicio"] == ini.isoformat()), None) or build_semana(ini, hoy, data, config, plan)
    if not s["stats"]["corridas"] and not s["plan"]:
        return None
    rojos = [light_on(ini + timedelta(days=i), data, config)["color"] for i in range(7)].count("rojo")
    acts, det = data["activities"], data["details"]
    carga, previa = (mt_carga.week_load(acts, det, i, config)["total"] for i in (ini, ini - timedelta(days=7)))
    plan_s = s["plan"]
    return {"inicio": s["inicio"], "fin": s["fin"], "n": s["n"],
            "sesiones_hechas": plan_s["hechas"] if plan_s else None, "sesiones_total": plan_s["total"] if plan_s else None,
            "pct": min(100, plan_s["pct"]) if plan_s and plan_s["pct"] is not None else None,
            "aviso_carga": (plan_s or {}).get("aviso_carga"),
            **({"faltaron": plan_s["faltaron"]} if plan_s and plan_s.get("faltaron") else {}),
            **({"nota": nota} if (nota := next((x["nota"] for x in s["sesiones"] if x.get("nota")), None)) else {}),
            "stats": s["stats"], "intensidad": s["intensidad"],
            "sugerencia": mt_semana.sugerencia_semana(plan_s["hechas"] if plan_s else 0, plan_s["total"] if plan_s else None,
                                              rojos, carga, previa, config)}


def tu_semana(hoy: date, data: dict, config: dict, plan: dict, semanas_hoy: list, corridas: list, carreras: list = ()):
    """«Tu semana» de Hoy (siempre en positivo): el domingo resume la semana en curso (se muestra desde las 18:00 de la persona) y el lunes
    la que acaba de terminar (todo el día); otros días None, y sin corridas ni plan en esa semana también. `desde` = fecha y hora local
    (sin zona) desde la que se pinta. `destacado` (uno solo, en este orden): récord de la semana (`corridas` = las de `corridas_todas`),
    la corrida más larga (con 2 o más) o semana completa del plan. Solo números y nombres de marca: nada de ids ni nombres de actividades.
    También sale para quien camina o entrena sin plan ni corridas (`dias_activos`; `km` = caminatas + corridas). `carrera` {marca, distancia_km,
    tiempo_s, tiempo «58:00»}: la carrera que se corrió esa semana (de `carreras`, la salida de `build_carreras`), para abrir el aviso con ella; None si no hubo."""
    if hoy.weekday() == 6:
        ini, desde = monday(hoy), datetime.combine(hoy, time(18))
    elif hoy.weekday() == 0:
        ini, desde = monday(hoy) - timedelta(days=7), datetime.combine(hoy, time(0))
    else:
        return None
    fin = ini + timedelta(days=6)
    s = next((x for x in semanas_hoy if x["inicio"] == ini.isoformat()), None) or build_semana(ini, hoy, data, config, plan)
    st, p = s["stats"], None if config.get("sin_plan") else s["plan"]
    dias_activos = len({mt_comun.day_of(a) for a in data["activities"] if mt_comun.classify(a, config) and ini <= mt_comun.day_of(a) <= fin})
    if not st["corridas"] and not p and not dias_activos:
        return None
    total = p["total"] if p and p["total"] else None
    corridas_s = [a for a in data["activities"] if mt_comun.classify(a, config) == "run" and ini <= mt_comun.day_of(a) <= fin]
    destacado = _record_semana(ini, fin, corridas)
    if not destacado:
        largas = [round((a.get("distance") or 0) / 1000, 1) for a in corridas_s]
        if (km_record := mt_larga.de_semana(ini, fin, data, config)) is not None:   # the longest run ever (3+ before): told with one run too
            destacado = {"tipo": "larga", "km": km_record, "record": True}
        elif len(largas) >= 2 and max(largas) > 0:
            destacado = {"tipo": "larga", "km": max(largas)}
    if not destacado and total and p["hechas"] >= total:
        destacado = {"tipo": "completa"}
    return {"inicio": ini.isoformat(), "fin": fin.isoformat(), "desde": desde.isoformat(timespec="minutes"),
            "pasada": hoy.weekday() == 0,   # Monday: the week that just ended («Tu semana pasada»)
            "sesiones_hechas": p["hechas"] if total else None, "sesiones_total": total,
            **({"faltaron": p["faltaron"]} if total and p.get("faltaron") else {}),
            # with runs the km and minutes are the RUNS' (what «5 corridas» counts); the walks come apart in `caminatas`/`km_caminatas`
            **({"km": st["km"], "minutos": st["minutos"], "caminatas": st["caminatas"], "km_caminatas": st["km_caminatas"]} if st["corridas"]
               else {"km": st["km_todo"], "minutos": st.get("minutos_todo", st["minutos"])}),
            "corridas": st["corridas"], "dias_activos": dias_activos,
            "carrera": _carrera_semana(ini, fin, carreras), "destacado": destacado}


DIAS_RECAP_MES = 7   # «Tu febrero» is told during the first 7 days of the next month


def _mes_de(dia: date, atras: int = 0) -> tuple[date, date]:
    """(first day, last day) of the month `atras` months before the one of `dia`."""
    primero = dia.replace(day=1)
    for _ in range(atras):
        primero = (primero - timedelta(days=1)).replace(day=1)
    siguiente = (primero + timedelta(days=32)).replace(day=1)
    return primero, siguiente - timedelta(days=1)


def tu_mes(hoy: date, data: dict, config: dict):
    """«Tu febrero» (first `DIAS_RECAP_MES` days of a month): the month that just ended as the weekly card tells a week: `cuenta` («3 corridas y
    1 caminata»), `dias_activos`, `km` and `minutos` (runs + walks), `larga` {tipo «corrida»|«caminata», km} (the longest run; with no runs the longest
    walk), the stamps/arrivals count `llegadas` is added by the web. `vs` {mes, km} only when the month before had activity and this one covered more
    km (never a line that sounds negative). None outside those days or with no activity in the month. Only numbers and month names."""
    if hoy.day > DIAS_RECAP_MES:
        return None
    ini, fin = _mes_de(hoy, 1)
    resumen = semanal.resumen_semana(ini, fin, data, config)
    en_mes = [a for a in data["activities"] if mt_comun.classify(a, config) and ini <= mt_comun.day_of(a) <= fin]
    if not en_mes:
        return None
    meses = i18n.csv("motor.meses_largos")
    corridas = [round((a.get("distance") or 0) / 1000, 1) for a in en_mes if mt_comun.classify(a, config) == "run"]
    caminatas = [round((a.get("distance") or 0) / 1000, 1) for a in en_mes if a["activityType"]["typeKey"] in semanal.WALK_TYPES]
    larga = {"tipo": "corrida", "km": max(corridas)} if corridas and max(corridas) > 0 else \
        {"tipo": "caminata", "km": max(caminatas)} if caminatas and max(caminatas) > 0 else None
    salida = {"titulo": tt("motor.tu_mes", mes=meses[ini.month - 1]), "mes": ini.strftime("%Y-%m"), "cuenta": resumen["cuenta"],
              "corridas": resumen["corridas"], "caminatas": resumen["caminatas"],
              "dias_activos": len({mt_comun.day_of(a) for a in en_mes}), "km": resumen["km_todo"], "minutos": round(resumen["minutos_todo"]),
              "larga": larga}
    ini_a, fin_a = _mes_de(hoy, 2)
    antes = semanal.resumen_semana(ini_a, fin_a, data, config)
    if (antes["corridas"] or antes["caminatas"]) and resumen["km_todo"] - antes["km_todo"] >= 0.1:
        salida["vs"] = {"mes": meses[ini_a.month - 1], "km": round(resumen["km_todo"] - antes["km_todo"], 1)}
    return salida


def _carrera_semana(ini: date, fin: date, carreras: list):
    """La carrera más reciente de `carreras` hecha entre ini y fin: {marca (5K, 10K, … o None), distancia_km, tiempo_s}; None sin carrera."""
    c = next((x for x in carreras if ini.isoformat() <= x["fecha"] <= fin.isoformat()), None)   # `build_carreras` va de la más nueva a la más vieja
    if c is None or not c.get("tiempo_s"):
        return None
    km = c["distancia_km"]
    marca = next((tt(f"motor.marca.{clave}") for clave, _, m in mt_carreras.MARCAS[2:] if abs(km - m / 1000) <= 0.1 * m / 1000), None)
    seg = c["tiempo_s"]
    tiempo = f"{seg // 3600}:{seg % 3600 // 60:02d}:{seg % 60:02d}" if seg >= 3600 else f"{seg // 60}:{seg % 60:02d}"
    return {"marca": marca, "distancia_km": km, "tiempo_s": seg, "tiempo": tiempo}


def _record_semana(ini: date, fin: date, corridas: list):
    """Mejor tiempo de una distancia (`fastestSplit_<m>`) hecho en ini..fin que baja el de antes de ini (como los récords de
    `celebraciones`: sin tiempo previo no hay récord). De la distancia más larga a la más corta; {tipo, marca} o None."""
    for clave, _, metros in reversed(mt_carreras.MARCAS):
        campo = f"fastestSplit_{metros}"
        viejas = [a[campo] for a in corridas if a.get(campo) and a["startTimeLocal"][:10] < ini.isoformat()]
        nuevas = [a[campo] for a in corridas if a.get(campo) and ini.isoformat() <= a["startTimeLocal"][:10] <= fin.isoformat()]
        if viejas and nuevas and round(min(nuevas)) < round(min(viejas)):
            return {"tipo": "record", "marca": tt(f"motor.marca.{clave}")}
    return None


SEMANAS_ANTES_PLAN = 13
SEMANAS_RECIENTES = 12   # hacia atrás desde hoy, fuera del plan: lo que mira el feed de Juntos (`feed.DIAS_ATRAS`)


def build_semanas(hoy: date, data: dict, config: dict, plan: dict):
    """(semanas_hoy, índice de la semana de hoy): las del plan (con repetidas), la de hoy y las pasadas con actividades que quedan fuera
    del plan (hasta 13 antes de que empiece; sin plan o ya terminado, seguidas hasta hoy desde la primera de las últimas 12)."""
    inicio = monday(date.fromisoformat(config["plan_start"]))
    total = _total_semanas(config, plan)
    # Hasta 13 semanas previas al plan, desde la primera con alguna actividad (solo calendario real, sin plan).
    previas = [monday(mt_comun.day_of(a)) for a in data["activities"]]
    previas = [x for x in previas if inicio - timedelta(weeks=SEMANAS_ANTES_PLAN) <= x < inicio]
    antes = {min(previas) + timedelta(weeks=i) for i in range((inicio - min(previas)).days // 7)} if previas else set()
    if monday(hoy) < inicio:
        antes.add(monday(hoy))   # la semana de hoy, aunque esté vacía, es «antes del plan»
    inicios = {inicio + timedelta(weeks=i) for i in range(total)} | {monday(hoy)} | antes
    # Sin plan, o con el plan ya terminado, las semanas que van de entonces a hoy: sin ellas esas actividades no salen en ningún lado.
    primera = monday(hoy) - timedelta(weeks=SEMANAS_RECIENTES)
    recientes = [x for x in (monday(mt_comun.day_of(a)) for a in data["activities"]) if primera <= x < monday(hoy)]
    huecos = {min(recientes) + timedelta(weeks=i) for i in range((monday(hoy) - min(recientes)).days // 7)} - inicios if recientes else set()
    inicios = sorted(inicios | huecos)
    # Siempre se abre en la semana de hoy; antes de que empiece el plan, esa semana liga a la semana 1.
    hoy_i = inicios.index(monday(hoy))
    empieza = {"plan_empieza": {"texto": texto_inicio_plan(inicio), "idx": inicios.index(inicio)}} if total and monday(hoy) < inicio else {}
    semanas = [{**build_semana(i, hoy, data, config, plan), **({"antes_plan": True} if i in antes else {}),
                **({"fuera_plan": True} if i in huecos else {}),
                **(empieza if i == monday(hoy) else {})} for i in inicios]
    return semanas, hoy_i


def build_weeks(hoy: date, data: dict, config: dict, plan: dict) -> list:
    """Serie de semanas (`semanal.serie_semanas`): minutos, km y trote/caminata de las corridas (y los minutos sin ese desglose),
    los minutos del plan y los entrenos."""
    out = []
    for ini in semanal.serie_semanas(hoy, plan, config):
        r = semanal.resumen_semana(ini, ini + timedelta(days=6), data, config)
        n = mt_semana.semana_del_plan(ini, config)
        semana = semana_en(plan, n, ini)
        out.append({"inicio": ini.isoformat(), "actual": ini == monday(hoy), "minutos": r["minutos"], "km": r["km"],
                    "min_trote": r["min_trote"], "min_camina": r["min_camina"], "min_sin_desglose": r["min_sin_desglose"],
                    "min_todo": r["minutos_todo"], "km_todo": r["km_todo"],   # runs + walks: a profile of someone who only walks
                    "plan_min": semanal.minutos_plan(semana),
                    "entrenos": entrenos_semana(ini, data, config)})
    return out


def entrenos_semana(ini: date, data, config) -> list:
    """Entrenos registrados en la semana, uno por tipo con su cuenta: [{"icono", "nombre", "n"}]. Primero corridas y
    carreras, luego cada categoría en el orden de la config. Las encadenadas (`metricas.corridas.unir_encadenadas`) ya son una sola."""
    if data is None or config is None:
        return []
    cuenta = {}
    for a in data["activities"]:
        c = mt_comun.classify(a, config)
        if c and ini <= mt_comun.day_of(a) < ini + timedelta(days=7):
            k = ("carrera" if mt_comun.carrera_de(a) else "run") if c == "run" else c
            cuenta[k] = cuenta.get(k, 0) + 1
    tipos = [("run", "correr", tt("motor.entreno.run")), ("carrera", "medalla", tt("motor.entreno.carrera"))] + \
        [(c["id"], c["icono"], c["nombre"]) for c in config["categorias"]]
    return [{"icono": ic, "nombre": nombre, "n": cuenta[k]} for k, ic, nombre in tipos if cuenta.get(k)]


DIAS_SIN_CORRER = 14


def retomar_sugerido(hoy: date, data: dict, config: dict, plan: dict, semanas_hoy: list, n_actual, pausa: bool):
    """Hoy sugiere «Repetir desde la semana X» si hay plan en curso y pasaron ≥ 14 días sin correr (Garmin o a mano; si nunca,
    desde el inicio del plan). X = la última semana con todas sus sesiones hechas (tope: la actual − 1; si no hay, 1).
    {"semana", "dias", "accion": "retomar"|"repetir", "ultima"} o None (sin plan, en pausa, enfermedad/lesión, plan terminado)."""
    if config.get("sin_plan") or pausa or n_actual is None or plan_terminado(hoy, config, plan):
        return None
    for e in config.get("eventos") or []:
        if e["tipo"] in ("enfermedad", "lesion") and date.fromisoformat(str(e["desde"])) <= hoy <= date.fromisoformat(str(e.get("hasta") or e["desde"])):
            return None
    dias_corridos = [mt_comun.day_of(a) for a in historial_corridas(data, config) + [a for a in data["activities"] if mt_comun.classify(a, config) == "run"]]
    ultima = max((d for d in dias_corridos if d <= hoy), default=None)
    desde = ultima or date.fromisoformat(config["plan_start"])
    dias = (hoy - desde).days
    if dias < DIAS_SIN_CORRER:
        return None
    completas = [s["n"] for s in semanas_hoy if s["estado"] == "pasada" and s.get("n") and s.get("plan")
                 and s["plan"]["total"] and s["plan"]["hechas"] == s["plan"]["total"] and s["n"] <= n_actual - 1]
    x = max(completas, default=1)
    return {"semana": x, "dias": dias, "accion": "repetir" if n_actual == 1 else "retomar", "ultima": ultima.isoformat() if ultima else None}
