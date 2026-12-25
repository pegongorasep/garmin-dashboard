"""Celebraciones de Hoy: qué logros están a la vista (función pura, sin saber qué vio cada teléfono).

Entrada: `hoy`, `semanas` (las de `build_semanas`: inicio, estado, plan{hechas,total}, sesiones[{id, name, estado, fecha, minutos}]),
`corridas` (historial + recientes, para los récords), `carreras` (las de `build_carreras`) e `inicio_plan`.
Salida: {"hoy": [...], "cuerpo": {...} | None}. Cada logro de `hoy` lleva {id, tipo, fecha, ...datos}; los ids son estables y no traen nada de Garmin.
La lista ya va en el orden de prioridad (`PRIORIDAD`); el teléfono decide qué es nuevo. Cada tipo tiene su función en `_DE`.
`cuerpo` (InBody) es la última medición contra la anterior.
"""
from datetime import date, timedelta

from dashboard.fechas import lunes
from dashboard.i18n import tt
from dashboard.metricas.carreras import MARCAS
from dashboard.metricas.inbody import composicion

PRIORIDAD = ("plan", "carrera", "semana", "record", "sesion")   # el mayor primero
FRACCION_PLAN = 2 / 3   # un plan cuenta como terminado con al menos esta parte de sus sesiones hechas


def plan_logrado(semanas: list, inicio) -> tuple[dict, str] | None:
    """Plan terminado (la regla de Hoy y de `web/logros`): la última semana del plan está completa o ya pasó y se hicieron 2/3 o más
    de sus sesiones. Devuelve ({semanas, hechas, total}, lunes de la última semana) o None. `semanas` son las de `build_semanas`."""
    con_plan = [s for s in semanas or [] if s.get("plan") and not s.get("antes_plan") and (s["plan"].get("total") or 0) > 0]
    if not inicio or not con_plan:
        return None
    ultima = max(con_plan, key=lambda s: s["inicio"])
    hechas, total = sum(s["plan"]["hechas"] for s in con_plan), sum(s["plan"]["total"] for s in con_plan)
    terminado = ultima["estado"] == "pasada" or ultima["plan"]["hechas"] >= ultima["plan"]["total"]
    if not terminado or hechas < FRACCION_PLAN * total:
        return None
    return {"semanas": len(con_plan), "hechas": hechas, "total": total}, ultima["inicio"]


def _hechas(semanas: list) -> list:
    """[(semana, sesión, id)] de cada sesión hecha. El id es `sesion:<fecha>:<k>`, con k la k-ésima hecha de ese día."""
    por_dia, out = {}, []
    for s in semanas:
        for e in s.get("sesiones") or []:
            if e.get("estado") == "hecha" and e.get("fecha"):
                k = por_dia[e["fecha"]] = por_dia.get(e["fecha"], -1) + 1
                out.append((s, e, f"sesion:{e['fecha']}:{k}"))
    return out


def _ventana(hoy: date) -> set:
    """Las fechas (ISO) en que un logro todavía se celebra: hoy y ayer."""
    return {hoy.isoformat(), (hoy - timedelta(days=1)).isoformat()}


def _sesiones(hoy: date, c: dict) -> list:
    """Sesión hecha hoy o ayer (ayer puede caer en la semana pasada)."""
    semanas, ventana = c["semanas"], _ventana(hoy)
    larga = c["mas_larga"][0] if c.get("mas_larga") else None   # «Tu más larga» (hoy.mas_larga): told on the session done today
    return [{"id": i, "tipo": "sesion", "fecha": e["fecha"], "nombre": e["name"], "minutos": round(e["minutos"] or 0),
             **({"mas_larga": larga} if larga and e["fecha"] == hoy.isoformat() else {})}
            for _, e, i in _hechas(semanas) if e["fecha"] in ventana]


def _semanas(hoy: date, c: dict) -> list:
    """Semana con todas sus sesiones hechas, la actual o la anterior. Sin plan (pausa) o sin sesiones no cuenta.
    `cubre`: ids de las sesiones de esa semana, para que el teléfono las dé por vistas con ella."""
    semanas = c["semanas"]
    actual = lunes(hoy)
    ids = {}
    for s, e, i in _hechas(semanas):
        ids.setdefault(s["inicio"], []).append((e["fecha"], i))
    out = []
    for s in semanas:
        ini = date.fromisoformat(s["inicio"])
        plan = s.get("plan")
        if ini not in (actual, actual - timedelta(days=7)) or not plan or plan["total"] <= 0 or plan["hechas"] < plan["total"]:
            continue
        hechas = [e for e in s.get("sesiones") or [] if e.get("estado") == "hecha"]
        propias = sorted(ids.get(s["inicio"], []))
        out.append({"id": f"semana:{s['inicio']}", "tipo": "semana", "fecha": propias[-1][0] if propias else s["inicio"],
                    "inicio": s["inicio"], "sesiones": plan["total"], "minutos": round(sum(e["minutos"] or 0 for e in hechas)),
                    "pasada": ini < actual, "cubre": [i for _, i in propias]})
    return out


def _planes(hoy: date, c: dict) -> list:
    """Plan terminado, la semana en que terminó o la siguiente."""
    logrado = plan_logrado(c["semanas"], c["inicio_plan"])
    if not logrado:
        return []
    detalle, ultima = logrado
    u = date.fromisoformat(ultima)
    if lunes(hoy) not in (u, u + timedelta(days=7)):
        return []
    return [{"id": f"plan:{c['inicio_plan']}", "tipo": "plan", "fecha": min(hoy, u + timedelta(days=6)).isoformat(), **detalle}]


def _carreras(hoy: date, c: dict) -> list:
    """Carrera reconocida (C3) de hoy o ayer; k = la k-ésima de ese día (de la más vieja a la más nueva)."""
    ventana, por_dia, out = _ventana(hoy), {}, []
    for r in reversed(c["carreras"]):   # build_carreras va de la más nueva a la más vieja
        k = por_dia[r["fecha"]] = por_dia.get(r["fecha"], -1) + 1
        if r["fecha"] in ventana:
            out.append({"id": f"carrera:{r['fecha']}:{k}", "tipo": "carrera", "fecha": r["fecha"], "km": r["distancia_km"], "tiempo_s": r["tiempo_s"]})
    return out


def _records(hoy: date, c: dict) -> list:
    """Mejor tiempo de una distancia (`fastestSplit_<m>`) hecho hoy o ayer que baja el de antes. Sin tiempo previo no hay récord (el primero
    de una distancia no se celebra) y la corrida más larga nunca cuenta. Va de la distancia más larga a la más corta."""
    ventana, out = _ventana(hoy), []
    for clave, _, metros in reversed(MARCAS):
        campo = f"fastestSplit_{metros}"
        viejas = [a[campo] for a in c["corridas"] if a.get(campo) and a["startTimeLocal"][:10] < min(ventana)]
        nuevas = [(a[campo], a["startTimeLocal"][:10]) for a in c["corridas"] if a.get(campo) and a["startTimeLocal"][:10] in ventana]
        if viejas and nuevas and round(min(nuevas)[0]) < round(min(viejas)):
            ahora, fecha = min(nuevas)
            out.append({"id": f"record:{metros}:{fecha}", "tipo": "record", "fecha": fecha, "nombre": tt(f"motor.marca.{clave}"),
                        "antes_s": round(min(viejas)), "ahora_s": round(ahora)})
    return out


GRASA_MIN = 0.5     # puntos de % de grasa menos que la medición anterior
MUSCULO_MIN = 0.3   # kg de músculo más que la medición anterior


def _cuerpo(inbody) -> dict | None:
    """Última medición InBody contra la anterior: {id, fecha, tipo: grasa|musculo|ambas|prime|None, superado, datos}.
    Va aunque `tipo` sea None (el teléfono necesita la fecha para saber hasta dónde vio). `prime` pesa más que la mejora y exige
    grasa igual o menor Y músculo igual o mayor que el prime ANTERIOR a esta medición; `superado` si alguna de las dos mejora."""
    comp = composicion(inbody)
    if not comp:
        return None
    *antes, ult = comp["mediciones"]
    out = {"id": f"inbody:{ult['fecha']}", "fecha": ult["fecha"], "tipo": None, "superado": False, "datos": {}}
    if not antes:
        return out
    prev = antes[-1]
    menos_grasa = round(prev["pgc"] - ult["pgc"], 6) >= GRASA_MIN
    mas_musculo = round(ult["mme_kg"] - prev["mme_kg"], 6) >= MUSCULO_MIN
    mejora = "ambas" if menos_grasa and mas_musculo else "grasa" if menos_grasa else "musculo" if mas_musculo else None
    prime = composicion({**inbody, "mediciones": sorted(inbody["mediciones"], key=lambda x: x["fecha"])[:-1]})["prime"]   # el prime sin contar la medición nueva
    dg, dm = round(prime["pgc"] - ult["pgc"], 6), round(ult["mme_kg"] - prime["mme_kg"], 6)
    es_prime = dg >= 0 and dm >= 0
    if not (mejora or es_prime):
        return out
    out["datos"] = {"pgc_antes": prev["pgc"], "pgc": ult["pgc"], "mme_antes": prev["mme_kg"], "mme": ult["mme_kg"], "mejora": mejora}
    if es_prime:
        out.update(tipo="prime", superado=dg > 0 or dm > 0)
        out["datos"].update(prime_pgc=prime["pgc"], prime_mme=prime["mme_kg"])
    else:
        out["tipo"] = mejora
    return out


_DE = {"plan": _planes, "carrera": _carreras, "semana": _semanas, "record": _records, "sesion": _sesiones}


def celebraciones(hoy: date, semanas: list, inbody=None, corridas=(), carreras=(), inicio_plan=None, mas_larga=()) -> dict:
    c = {"semanas": semanas, "corridas": corridas, "carreras": carreras, "inicio_plan": inicio_plan, "mas_larga": mas_larga}
    lista = [x for tipo in PRIORIDAD for x in _DE[tipo](hoy, c)]
    return {"hoy": lista, "cuerpo": _cuerpo(inbody)}
