"""Cuenta regresiva de la próxima carrera para Hoy (`data.json` › `cuenta_regresiva`). Puro: sin I/O ni reloj.

La carrera sale de las metas de `config` (las mismas que `plan.eventos` tipo carrera). Se esconde cuando ya se detectó (hay una
corrida marcada carrera ese día, `metricas/carreras.marcar`) o cuando pasó el día; entonces toca la siguiente."""
from datetime import date

DIAS_TARJETA = 7   # a esta distancia o menos, el renglón crece a tarjeta


def _quedan(fecha: date, de_paso: bool, semanas: list, idx: int) -> int | None:
    """Sesiones pendientes antes de la carrera, solo si cae en la semana en curso (si no, faltarían las de la que sigue). None si no hay dato.
    La carrera de paso ocupa una sesión del plan (no cuenta); la de un plan de carrera no va en el plan."""
    try:
        sem = semanas[idx]
    except (IndexError, TypeError):
        return None
    if not sem or not sem.get("plan") or sem.get("estado") != "actual" or fecha.isoformat() > (sem.get("fin") or ""):
        return None
    pendientes = sum(1 for s in sem.get("sesiones") or [] if s.get("estado") == "pendiente")
    if de_paso:
        pendientes -= 1
    return pendientes if pendientes > 0 else None


def cuenta_regresiva(hoy: date, config: dict, carreras=(), semanas=(), idx: int = 0) -> dict | None:
    """{nombre, fecha, dias, modo: "renglon"|"tarjeta", quedan?} de la carrera más próxima por venir, o None."""
    hechas = {c.get("fecha") for c in carreras or []}
    futuras = sorted((m["fecha"], m.get("nombre") or "", bool(m.get("de_paso"))) for m in config.get("metas") or []
                     if m.get("fecha") and m["fecha"] >= hoy.isoformat() and m["fecha"] not in hechas)
    if not futuras:
        return None
    iso, nombre, de_paso = futuras[0]   # dos metas el mismo día: una sola
    fecha = date.fromisoformat(iso[:10])
    dias = (fecha - hoy).days
    out = {"nombre": nombre, "fecha": iso[:10], "dias": dias, "modo": "tarjeta" if dias <= DIAS_TARJETA else "renglon"}
    if 2 <= dias <= DIAS_TARJETA:
        quedan = _quedan(fecha, de_paso, list(semanas or []), idx or 0)
        if quedan:
            out["quedan"] = quedan
    return out
