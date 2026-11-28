"""Celebraciones de Hoy: qué logros están a la vista (función pura, sin saber qué vio cada teléfono).

Entrada: `hoy` y `semanas` (las de `build_semanas`: inicio, estado, plan{hechas,total}, sesiones[{id, name, estado, fecha, minutos}]).
Salida: {"hoy": [...], "cuerpo": None}. Cada logro de `hoy` lleva {id, tipo, fecha, ...datos}; los ids son estables y no traen nada de Garmin.
La lista ya va en el orden de prioridad (`PRIORIDAD`); el teléfono decide qué es nuevo. Hoy hay `sesion` y `semana`; `plan`, `carrera` y
`record` (C6) y `cuerpo` (C5) entran aquí con su propia función en `_DE`.
"""
from datetime import date, timedelta

from dashboard.fechas import lunes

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


_DE = {"sesion": _sesiones, "semana": _semanas}


def celebraciones(hoy: date, semanas: list) -> dict:
    lista = [x for tipo in PRIORIDAD if tipo in _DE for x in _DE[tipo](hoy, semanas)]
    return {"hoy": lista, "cuerpo": None}
