"""Celebraciones de Hoy: qué logros están a la vista (función pura, sin saber qué vio cada teléfono).

Entrada: `hoy` y `semanas` (las de `build_semanas`: inicio, estado, plan{hechas,total}, sesiones[{id, name, estado, fecha, minutos}]).
Salida: {"hoy": [...], "cuerpo": {...} | None}. Cada logro de `hoy` lleva {id, tipo, fecha, ...datos}; los ids son estables y no traen nada de Garmin.
La lista ya va en el orden de prioridad (`PRIORIDAD`); el teléfono decide qué es nuevo. Hoy hay `sesion` y `semana`; `plan`, `carrera` y
`record` (C6) entran aquí con su propia función en `_DE`. `cuerpo` (InBody) es la última medición contra la anterior.
"""
from datetime import date, timedelta

from dashboard.fechas import lunes
from dashboard.metricas.inbody import composicion

PRIORIDAD = ("plan", "carrera", "semana", "record", "sesion")   # el mayor primero


def _hechas(semanas: list) -> list:
    """[(semana, sesión, id)] de cada sesión hecha. El id es `sesion:<fecha>:<k>`, con k la k-ésima hecha de ese día."""
    por_dia, out = {}, []
    for s in semanas:
        for e in s.get("sesiones") or []:
            if e.get("estado") == "hecha" and e.get("fecha"):
                k = por_dia[e["fecha"]] = por_dia.get(e["fecha"], -1) + 1
                out.append((s, e, f"sesion:{e['fecha']}:{k}"))
    return out


def _sesiones(hoy: date, semanas: list) -> list:
    """Sesión hecha hoy o ayer (ayer puede caer en la semana pasada)."""
    ventana = {hoy.isoformat(), (hoy - timedelta(days=1)).isoformat()}
    return [{"id": i, "tipo": "sesion", "fecha": e["fecha"], "nombre": e["name"], "minutos": round(e["minutos"] or 0)}
            for _, e, i in _hechas(semanas) if e["fecha"] in ventana]


def _semanas(hoy: date, semanas: list) -> list:
    """Semana con todas sus sesiones hechas, la actual o la anterior. Sin plan (pausa) o sin sesiones no cuenta.
    `cubre`: ids de las sesiones de esa semana, para que el teléfono las dé por vistas con ella."""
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


_DE = {"sesion": _sesiones, "semana": _semanas}


def celebraciones(hoy: date, semanas: list, inbody=None) -> dict:
    lista = [x for tipo in PRIORIDAD if tipo in _DE for x in _DE[tipo](hoy, semanas)]
    return {"hoy": lista, "cuerpo": _cuerpo(inbody)}
