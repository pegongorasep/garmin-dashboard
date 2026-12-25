"""Datos inventados para las cuentas de prueba (`@prueba.test`): llenarlas, reiniciarlas y «llega una corrida». Se guardan
igual que los reales, así que la app no distingue. Solo lo usa `cuentas_prueba`, que es quien comprueba que la cuenta sea de
prueba (hay una prueba que vigila que nadie más lo importe)."""
import hashlib
import random
import secrets
from datetime import date, timedelta

import sqlalchemy as sa
from sqlalchemy.orm import Session

from dashboard.ajustes import config_por_defecto
from dashboard.construir.comun import week_assignment
from dashboard.fechas import lunes
from dashboard.metricas import comun as mt_comun
from dashboard.metricas import semana as mt_semana
from plan import motor_v6, simulador

from . import calculo, cambios, datos, grupos, manual, onboarding, plan_nuevo, plan_vivo, primer_inicio, salidas, viaje_estado
from .modelos import (ActividadManual, Ajustes, AvisoOculto, CacheData, Cambio, Coach, CodigoLogin, CodigoOAuth, Consentimiento,
                      DatoGarmin, FotoPerfil, InBody, LigaLogin, Logro, Lectura, NotificacionApagada, NotificacionEnviada, Plan, Sincronizacion,
                      Subida, SuscripcionPush, Dispositivo, TokenOAuth, Usuario)
from .privacidad import VERSION_AVISO

PARTES = ("corridas", "entrenos", "salud", "plan", "inbody")
TIPOS_INBODY = ("grasa", "musculo", "ambas", "prime", "sin_mejora")
# tipo de datos de prueba que se puede elegir -> persona del simulador de la que salen sus semanas y su plan
HISTORIALES = {"constante": "base_intermedia", "empezando": "novata_trota_camina", "crossfit": "pedro_like"}
RITMO_TROTE = {"empezando": (8.0, 9.5), "constante": (6.2, 7.2), "crossfit": (5.8, 6.8)}   # min/km
RITMO_CAMINATA = (11.0, 13.0)
FC_PROM = {"running": (134, 150), "hiit": (128, 150), "strength_training": (105, 125)}
ZONAS_PESO = {"running": (0.12, 0.68, 0.20, 0.0, 0.0), "hiit": (0.15, 0.25, 0.30, 0.22, 0.05),
              "strength_training": (0.45, 0.25, 0.05, 0.0, 0.0)}   # fracción del tiempo en Z1..Z5
SEMANAS_DE_PLAN = 3     # semanas del plan que ya pasaron al llenarlo: hoy cae en la 4
DIAS_CORRIDA = (1, 3, 5, 6, 0, 2, 4)   # en qué día (0 = lunes) cae la sesión 1, 2, 3... de la semana
SEMANAS_ENTRENOS = 12
DIAS_SALUD = 70
ZONAS_FC = [{"sport": "DEFAULT", "trainingMethod": "HR_RESERVE", "maxHeartRateUsed": 188, "restingHeartRateUsed": 54,
             "zone1Floor": 121, "zone2Floor": 134, "zone3Floor": 148, "zone4Floor": 161, "zone5Floor": 175}]


def _id(semilla: str) -> str:
    return hashlib.sha256(semilla.encode()).hexdigest()[:16]


def _actividad(ident: str, inicio: str, tipo: str, segundos: int, azar: random.Random) -> dict:
    fc = azar.randint(*FC_PROM[tipo])
    a = {"id": ident, "es_carrera": False, "startTimeLocal": inicio, "activityType": {"typeKey": tipo},
         "duration": segundos, "averageHR": fc, "maxHR": fc + azar.randint(14, 28)}
    a.update({f"hrTimeInZone_{z}": int(segundos * peso) for z, peso in enumerate(ZONAS_PESO[tipo], 1)})
    return a


def inventar_historial(historial: str, hoy: date, semilla: str) -> tuple[list, dict]:
    """(actividades, detalles) con la forma del paquete del tubo: las últimas 8 semanas más la actual hasta ayer.
    Misma semilla, mismos datos."""
    persona = simulador.persona_por_id(HISTORIALES[historial])
    semanas = [*persona["historial"], persona["historial"][-1]]   # la última se repite como semana en curso
    base = simulador.actividades_sinteticas({**persona, "historial": semanas}, (lunes(hoy) + timedelta(days=7)).isoformat())
    azar = random.Random(semilla)
    actividades, detalles = [], {}
    for i, a in enumerate(base):
        if a["startTimeLocal"][:10] >= hoy.isoformat():
            continue
        tipo = a["activityType"]["typeKey"]
        factor = azar.uniform(0.9, 1.1)
        nueva = _actividad(_id(f"{semilla}:{i}"), a["startTimeLocal"], tipo, int(a["duration"] * factor), azar)
        if tipo == "running":
            ritmo = azar.uniform(*RITMO_TROTE[historial])
            tramos = []
            for t in a.get("splitSummaries") or []:
                seg = int(t["duration"] * factor)
                corre = t["splitType"] == "RWD_RUN"
                paso = ritmo if corre else azar.uniform(*RITMO_CAMINATA)
                tramos.append({"tipo": t["splitType"], "seg": seg, "m": round(seg / 60 / paso * 1000),
                               "fc": nueva["averageHR"] + (4 if corre else -10), "n": t["noOfSplits"]})
            if tramos:
                detalles[nueva["id"]] = {"splits": tramos}
            nueva["distance"] = sum(t["m"] for t in tramos) if tramos else round(nueva["duration"] / 60 / ritmo * 1000)
        actividades.append(nueva)
    return actividades, detalles


def corrida_de_sesion(sesion: dict, dia: date, hora: int, historial: str, ident: str) -> dict:
    """Una corrida que cumple esa sesión del plan (con sus minutos en Z3+ si es de calidad)."""
    azar = random.Random(ident)
    segundos = int(sesion["minutes"] * 60)
    a = _actividad(ident, f"{dia.isoformat()} {hora:02d}:00:00", "running", segundos, azar)
    if sesion.get("tipo") == "calidad":
        fuertes = min(segundos, int((sesion.get("objetivo") or {}).get("minutos", 0) * 60))
        a.update({"hrTimeInZone_1": 0, "hrTimeInZone_2": segundos - fuertes, "hrTimeInZone_3": fuertes})
    a["distance"] = round(segundos / 60 / azar.uniform(*RITMO_TROTE[historial]) * 1000)
    return a


def _plan_de_la_cuenta(db: Session, u: Usuario, hoy: date) -> tuple[dict, dict] | None:
    """(config, plan efectivo) si la cuenta tiene plan; None si no."""
    if u.sin_plan or db.get(Ajustes, u.id) is None or db.get(Plan, u.id) is None:
        return None
    cfg = plan_vivo.con_pausas(calculo.config_de(db, u), hoy)
    return cfg, plan_vivo.plan_efectivo(calculo.plan_de(db, u), cfg)


def corridas(db: Session, u: Usuario, historial: str, hoy: date) -> tuple[list, dict]:
    """Sin plan: las semanas de la persona inventada. Con plan: además, cada semana pasada del plan cumplida y, de la
    actual, las sesiones cuyo día ya pasó (la última siempre queda pendiente, para «llega una corrida»)."""
    con_plan = _plan_de_la_cuenta(db, u, hoy)
    if con_plan is None:
        acts, detalles = inventar_historial(historial, hoy, u.correo)
        return [a for a in acts if a["activityType"]["typeKey"] == "running"], detalles
    cfg, plan = con_plan
    inicio = date.fromisoformat(cfg["plan_start"])
    acts, detalles = inventar_historial(historial, min(inicio, hoy), u.correo)   # lo de antes del plan
    acts = [a for a in acts if a["activityType"]["typeKey"] == "running"]
    semanas = {w["n"]: w for w in plan["weeks"]}
    for i, n in enumerate(mt_semana.secuencia_de(cfg)):
        lun = inicio + timedelta(weeks=i)
        if lun > hoy or n not in semanas:
            continue
        sesiones = semanas[n]["sessions"]
        if lun == lunes(hoy):
            sesiones = sesiones[:-1]
        for j, s in enumerate(sesiones):
            dia = lun + timedelta(days=DIAS_CORRIDA[j % len(DIAS_CORRIDA)])
            if dia < hoy:
                acts.append(corrida_de_sesion(s, dia, 7, historial, _id(f"{u.correo}:plan:{i}:{j}")))
    return acts, detalles


def entrenos(historial: str, hoy: date, semilla: str) -> list:
    """Lo que no es correr, hasta ayer: CrossFit cuatro días (tipo `crossfit`) o fuerza dos días a la semana."""
    tipo, dias, minutos = ("hiit", (0, 1, 3, 4), 45) if historial == "crossfit" else ("strength_training", (0, 3), 35)
    azar = random.Random(f"{semilla}:entrenos")
    out = []
    for semana in range(SEMANAS_ENTRENOS, -1, -1):
        for d in dias:
            dia = lunes(hoy) - timedelta(weeks=semana) + timedelta(days=d)
            if dia < hoy:
                out.append(_actividad(_id(f"{semilla}:e:{dia}"), f"{dia.isoformat()} 18:00:00", tipo,
                                      int(minutos * 60 * azar.uniform(0.9, 1.1)), azar))
    return out


def salud(hoy: date, semilla: str) -> dict:
    """FC en reposo, sueño y HRV de cada noche, hasta hoy."""
    azar = random.Random(f"{semilla}:salud")
    dias = [(hoy - timedelta(days=i)).isoformat() for i in range(DIAS_SALUD - 1, -1, -1)]
    return {
        "daily_summaries": [{"calendarDate": d, "heartRate": {"restingValue": azar.randint(52, 56)}} for d in dias],
        "sleep": [{"calendarDate": d, "sleepTimeSeconds": azar.randint(int(6.8 * 3600), int(8.3 * 3600))} for d in dias],
        "hrv": [{"calendarDate": d, "lastNightAvg": azar.randint(50, 62), "status": "BALANCED",
                 "baseline": {"lowUpper": 42, "balancedLow": 46, "balancedUpper": 66}} for d in dias],
    }


def mediciones(hoy: date) -> list:
    """Tres InBody inventados: mejoran y la última retrocede un poco (el prime queda en la de en medio, así «Nuevo InBody» puede
    dar mejora sin prime)."""
    return [{"fecha": (hoy - timedelta(days=hace)).isoformat(), "peso_kg": peso, "mme_kg": mme, "pgc": pgc,
             "puntuacion": puntos, "grasa_visceral": visceral}
            for hace, peso, mme, pgc, puntos, visceral in ((84, 74.8, 31.2, 24.6, 72, 9), (42, 73.0, 33.0, 21.0, 79, 7),
                                                           (7, 73.9, 32.0, 22.5, 75, 8))]


def nuevo_inbody(db: Session, u: Usuario, hoy: date, tipo: str) -> str:
    """Agrega una medición InBody que mejora grasa / músculo / ambas, que es prime o que no mejora nada (`TIPOS_INBODY`), contra la
    última. Va de hoy (o el día siguiente a la última si ya hay una de hoy). Devuelve "lista" o "sin_inbody". Hace commit."""
    meds = cambios.instantanea(db, u.id, ("inbody",))["inbody"]
    if not meds:
        return "sin_inbody"
    ult = meds[-1]
    pgc, mme = ult["pgc"], ult["mme_kg"]
    if tipo == "prime":   # el prime es la de menos grasa (sin marca): menos grasa que todas y más músculo que todas
        pgc, mme = min(m["pgc"] for m in meds) - 0.3, max(m["mme_kg"] for m in meds) + 0.2
    else:
        pgc -= 0.8 if tipo in ("grasa", "ambas") else 0
        mme += 0.5 if tipo in ("musculo", "ambas") else 0
    fecha = max(hoy, date.fromisoformat(ult["fecha"]) + timedelta(days=1)).isoformat()
    nueva = {**ult, "fecha": fecha, "pgc": round(pgc, 1), "mme_kg": round(mme, 1), "peso_kg": round(ult["peso_kg"] - 0.4, 1)}
    nueva.pop("masa_grasa_kg", None)
    cambios.aplicar_cambio(db, u, None, "sistema", f"InBody de prueba ({tipo})", {"inbody": [*meds, nueva]})
    db.execute(sa.delete(CacheData).where(CacheData.usuario_id == u.id))
    db.commit()
    return "lista"


def _poner_plan(db: Session, u: Usuario, historial: str, hoy: date, terminado: bool = False) -> None:
    """Plan nuevo para la cuenta: con `SEMANAS_DE_PLAN` semanas ya pasadas o, con `terminado`, con hoy en su última semana."""
    persona = simulador.persona_por_id(HISTORIALES[historial])
    entrada = simulador.entrada_v6(persona)
    inicio = lunes(hoy) - timedelta(weeks=SEMANAS_DE_PLAN)
    plan = motor_v6.generar_v6({**entrada, "inicio": inicio.isoformat()})
    if terminado:
        inicio = lunes(hoy) - timedelta(weeks=len(plan["weeks"]) - 1)
        plan = motor_v6.generar_v6({**entrada, "inicio": inicio.isoformat()})
    carrera = plan["meta"].get("carrera")
    fecha = (inicio + timedelta(weeks=carrera["semanas"], days=-1)).isoformat() if carrera else ""
    crudo = plan_nuevo.crudo_nuevo(None, plan, {"edad": str(persona["edad"]), "zona": "America/Merida", "fecha": fecha}, u.sensor)
    crudo["inbody"] = True
    cambios.aplicar_cambio(db, u, None, "sistema", "Plan de prueba", {"ajustes": crudo, "plan": plan})
    u.sin_plan = False


def _borrar_actividades(db: Session, uid: int, de_correr: bool) -> None:
    """Las actividades (de Garmin y a mano) que son corridas, o las que no lo son."""
    config = config_por_defecto()
    suya = lambda a: (mt_comun.classify(a, config) == "run") == de_correr   # noqa: E731
    claves = [d.clave for d in db.scalars(sa.select(DatoGarmin).where(DatoGarmin.usuario_id == uid, DatoGarmin.tipo == "actividad"))
              if suya(d.contenido)]
    db.execute(sa.delete(DatoGarmin).where(DatoGarmin.usuario_id == uid, DatoGarmin.tipo.in_(("actividad", "detalle")),
                                           DatoGarmin.clave.in_(claves)))
    for f in manual.de_persona(db, uid):
        if suya(manual.a_actividad(f)):
            salidas.borrar_ruta(db, f.id)
            db.delete(f)


def completar_perfil(db: Session, u: Usuario, apellido: str) -> None:
    """Lo que pide /perfil la primera vez, para que al entrar se vaya directo a Hoy."""
    if onboarding.completo(db, u):
        return
    u.nombre = u.nombre or u.correo.partition("@")[0].capitalize()
    u.apellido = u.apellido or apellido
    if not onboarding.tiene_aviso(db, u):
        db.add(Consentimiento(usuario_id=u.id, version_aviso=VERSION_AVISO))
        if db.get(Ajustes, u.id) is None:
            u.sin_plan = True


def llenar(db: Session, u: Usuario, historial: str, partes: set, hoy: date, apellido: str) -> None:
    """Reemplaza con datos inventados lo que venga en `partes` (de `PARTES`); lo demás no se toca. Hace commit."""
    completar_perfil(db, u, apellido)
    db.flush()
    if "plan" in partes:   # primero: las corridas se arman para cumplirlo
        _poner_plan(db, u, historial, hoy)
    archivos: dict = {"activities": [], "activity_details": {}}
    if "corridas" in partes:
        _borrar_actividades(db, u.id, de_correr=True)
        db.execute(sa.delete(DatoGarmin).where(DatoGarmin.usuario_id == u.id, DatoGarmin.tipo.in_(("historial", "zonas"))))
        acts, detalles = corridas(db, u, historial, hoy)
        archivos["activities"] += acts
        archivos["activity_details"] = detalles
        archivos["hr_zones"] = ZONAS_FC
    if "entrenos" in partes:
        _borrar_actividades(db, u.id, de_correr=False)
        archivos["activities"] += entrenos(historial, hoy, u.correo)
    if "salud" in partes:
        db.execute(sa.delete(DatoGarmin).where(DatoGarmin.usuario_id == u.id, DatoGarmin.tipo.in_(("dia", "sueno", "hrv"))))
        archivos["daily"] = salud(hoy, u.correo)
    # with data from a watch, Hoy stops asking to connect it (as if skipped), so the week stays visible
    if partes & {"corridas", "salud"} and db.get(AvisoOculto, (u.id, primer_inicio.AVISO_RELOJ)) is None:
        db.add(AvisoOculto(usuario_id=u.id, aviso_id=primer_inicio.AVISO_RELOJ, huella="0"))
    db.flush()
    datos.guardar_paquete(db, u.id, {"archivos": archivos})
    if "inbody" in partes:
        cambios.aplicar_cambio(db, u, None, "sistema", "InBody de prueba", {"inbody": mediciones(hoy)})
    db.execute(sa.delete(CacheData).where(CacheData.usuario_id == u.id))
    db.commit()


def reiniciar(db: Session, u: Usuario) -> None:
    """Como recién creada: borra todo lo suyo menos el correo y las sesiones abiertas (basta recargar). Hace commit."""
    uid = u.id
    grupos.quitar_de_todos(db, uid, aviso=False)
    viaje_estado.borrar_viaje(db, uid)
    db.execute(sa.delete(Coach).where(sa.or_(Coach.atleta_id == uid, Coach.coach_id == uid)))
    db.execute(sa.delete(Cambio).where(Cambio.atleta_id == uid))
    db.execute(sa.update(Cambio).where(Cambio.autor_id == uid).values(autor_id=None))
    salidas.borrar_rutas_de(db, uid)
    for modelo in (CacheData, LigaLogin, CodigoLogin, CodigoOAuth, TokenOAuth, Consentimiento, DatoGarmin, FotoPerfil, Subida,
                   Sincronizacion, AvisoOculto, Logro, Ajustes, Plan, InBody, ActividadManual,
                   SuscripcionPush, Dispositivo, NotificacionApagada, NotificacionEnviada, Lectura):
        db.execute(sa.delete(modelo).where(modelo.usuario_id == uid))
    limpio = {c.name: (c.default.arg if c.default is not None and c.default.is_scalar else None)
              for c in Usuario.__table__.columns if c.name not in ("id", "correo", "creado", "es_admin")}
    for nombre, valor in limpio.items():
        setattr(u, nombre, valor)
    db.commit()


def llega_corrida(db: Session, u: Usuario, hoy: date) -> tuple[str, dict | None]:
    """Agrega una corrida de hoy que cumple la siguiente sesión pendiente de la semana. Devuelve (resultado, sesión):
    "lista" con la sesión, o "sin_plan", "sin_semana" o "completa" sin ella. Hace commit."""
    con_plan = _plan_de_la_cuenta(db, u, hoy)
    if con_plan is None:
        return "sin_plan", None
    cfg, plan = con_plan
    data = calculo.datos_de(db, u, db.get(Ajustes, u.id).config)
    semana, estado = week_assignment(hoy, data, cfg, plan)
    if semana is None:
        return "sin_semana", None
    pendiente = next((e for e in estado if e["estado"] != "hecha"), None)
    if pendiente is None:
        return "completa", None
    sesion = next(s for s in semana["sessions"] if s["id"] == pendiente["id"])
    de_hoy = sum(1 for a in data["activities"] if a["startTimeLocal"][:10] == hoy.isoformat())
    nueva = corrida_de_sesion(sesion, hoy, min(6 + 2 * de_hoy, 23), "constante", secrets.token_hex(8))
    datos.guardar_paquete(db, u.id, {"archivos": {"activities": [nueva]}})
    db.execute(sa.delete(CacheData).where(CacheData.usuario_id == u.id))
    db.commit()
    return "lista", {**sesion, "name": pendiente["name"]}


def completa_semana(db: Session, u: Usuario, hoy: date, pasada: bool = False) -> tuple[str, int]:
    """Deja hechas TODAS las sesiones de la semana actual (corridas hasta hoy) o de la pasada. Devuelve (resultado, corridas agregadas):
    "lista", "sin_plan", "sin_semana" (esa semana no está en el plan), "completa" (ya estaba) o "incompleta" (la asignación no las
    cuenta todas). Cada corrida va el día que le toca a su sesión, o el último día válido; varias el mismo día salen con horas
    separadas (2 h) y, al ser corridas, nunca se encadenan. Hace commit."""
    con_plan = _plan_de_la_cuenta(db, u, hoy)
    if con_plan is None:
        return "sin_plan", 0
    cfg, plan = con_plan
    lun = lunes(hoy) - timedelta(days=7 * pasada)
    limite = min(lun + timedelta(days=6), hoy)
    data = calculo.datos_de(db, u, db.get(Ajustes, u.id).config)
    semana, estado = week_assignment(lun, data, cfg, plan, hasta=limite)
    if semana is None or limite < lun:
        return "sin_semana", 0
    nuevas = []
    for _ in range(len(semana["sessions"])):
        pendiente = next((e for e in estado if e["estado"] != "hecha"), None)
        if pendiente is None:
            break
        j = next(i for i, s in enumerate(semana["sessions"]) if s["id"] == pendiente["id"])
        dia = min(lun + timedelta(days=DIAS_CORRIDA[j % len(DIAS_CORRIDA)]), limite)
        antes = sum(1 for a in data["activities"] if a["startTimeLocal"][:10] == dia.isoformat())
        a = corrida_de_sesion(semana["sessions"][j], dia, min(6 + 2 * antes, 23), "constante", secrets.token_hex(8))
        data["activities"].append(a)
        nuevas.append(a)
        _, estado = week_assignment(lun, data, cfg, plan, hasta=limite)
    if not nuevas:
        return "completa", 0
    datos.guardar_paquete(db, u.id, {"archivos": {"activities": nuevas}})
    db.execute(sa.delete(CacheData).where(CacheData.usuario_id == u.id))
    db.commit()
    return ("lista" if all(e["estado"] == "hecha" for e in estado) else "incompleta"), len(nuevas)


def _guardar_corrida(db: Session, u: Usuario, *nuevas: dict) -> None:
    datos.guardar_paquete(db, u.id, {"archivos": {"activities": list(nuevas)}})
    db.execute(sa.delete(CacheData).where(CacheData.usuario_id == u.id))
    db.commit()


def _corrida_suelta(dia: date, hora: int, **campos) -> dict:
    """Una corrida de 5 km en 30 min, con los campos que se pidan encima (`fastestSplit_1000`, `eventType`...)."""
    a = _actividad(secrets.token_hex(8), f"{dia.isoformat()} {hora:02d}:00:00", "running", 1800, random.Random())
    return {**a, "distance": 5000, **campos}


def _corridas_de(db: Session, u: Usuario) -> list:
    todo = datos.leer_archivos(db, u.id)
    config = config_por_defecto()
    return [a for a in [*todo["activities"], *(todo["historial"] or [])] if mt_comun.classify(a, config) == "run"]


def nuevo_record(db: Session, u: Usuario, hoy: date) -> str:
    """Una corrida de hoy con el km más rápido de la cuenta (12 s menos que el mejor). Sin tiempo anterior, antes agrega una corrida
    vieja que lo da (el primer tiempo de una distancia no es récord). Devuelve "lista" o "sin_corridas". Hace commit."""
    corridas = _corridas_de(db, u)
    if not corridas:
        return "sin_corridas"
    previos = [a["fastestSplit_1000"] for a in corridas if a.get("fastestSplit_1000")]
    nuevas = [] if previos else [_corrida_suelta(hoy - timedelta(days=40), 7, fastestSplit_1000=330)]
    mejor = min(previos or [330])
    hora = min(6 + 2 * sum(1 for a in corridas if a["startTimeLocal"][:10] == hoy.isoformat()), 23)
    _guardar_corrida(db, u, *nuevas, _corrida_suelta(hoy, hora, fastestSplit_1000=mejor - 12))
    return "lista"


def nueva_carrera(db: Session, u: Usuario, hoy: date) -> str:
    """Una corrida de hoy que Garmin marca como carrera (5 km). Devuelve "lista" o "sin_corridas". Hace commit."""
    corridas = _corridas_de(db, u)
    if not corridas:
        return "sin_corridas"
    hora = min(6 + 2 * sum(1 for a in corridas if a["startTimeLocal"][:10] == hoy.isoformat()), 23)
    _guardar_corrida(db, u, _corrida_suelta(hoy, hora, eventType={"typeKey": "race"}))
    return "lista"


def termina_plan(db: Session, u: Usuario, hoy: date) -> tuple[str, int]:
    """Cambia el plan por uno cuya última semana es esta, con todo hecho (corridas de las semanas pasadas y de esta hasta hoy).
    Devuelve (resultado, corridas de la semana actual): "lista", "sin_plan" o "incompleta". Hace commit."""
    if _plan_de_la_cuenta(db, u, hoy) is None:
        return "sin_plan", 0
    _poner_plan(db, u, "constante", hoy, terminado=True)
    _borrar_actividades(db, u.id, de_correr=True)
    db.execute(sa.delete(DatoGarmin).where(DatoGarmin.usuario_id == u.id, DatoGarmin.tipo == "historial"))
    acts, detalles = corridas(db, u, "constante", hoy)
    datos.guardar_paquete(db, u.id, {"archivos": {"activities": acts, "activity_details": detalles}})
    db.execute(sa.delete(CacheData).where(CacheData.usuario_id == u.id))
    db.commit()
    resultado, n = completa_semana(db, u, hoy)
    return ("incompleta" if resultado == "incompleta" else "lista"), n
