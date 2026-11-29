"""Tu viaje: cuentas puras (sin I/O ni reloj). Las rutas vienen de `viaje/<pais>.yaml`; los km, de `web/viaje_km.py`.
Las actividades son listas de (fecha, km) ordenables por fecha."""
from datetime import date, timedelta


def km_tramo(actividades: list, desde: date, descuento_km: float = 0.0, km_fijo: float | None = None) -> float:
    """Km de un tramo: `km_fijo` si ya se cerró; si no, lo hecho desde `desde` menos `descuento_km`, nunca menos de 0."""
    if km_fijo is not None:
        return float(km_fijo)
    return max(0.0, sum(km for f, km in actividades if f >= desde) - (descuento_km or 0.0))


def previos(km_fijos: list, ruta_km: float) -> float:
    """Km ya hechos en una ruta por tramos cerrados (en orden): al llegar a `ruta_km` (±0.01) la ruta se completó y se vuelve a 0."""
    acumulado = 0.0
    for km in km_fijos:
        acumulado += max(0.0, km or 0.0)
        if acumulado >= ruta_km - 0.01:
            acumulado = 0.0
    return round(acumulado, 3)


def avance(ruta: dict, km: float) -> dict:
    """Dónde va quien lleva `km` en la ruta: parada actual (la inicial si aún no pasa la primera) y siguiente, % (0-100) y sobrante."""
    total = ruta["km"]
    hechos = max(0.0, km)
    paradas = ruta["paradas"]
    pasadas = [p for p in paradas if p["km"] <= hechos]
    siguiente = next((p for p in paradas if p["km"] > hechos), None)
    return {"km": round(min(hechos, total), 1), "km_ruta": total, "pct": round(min(100.0, hechos / total * 100), 1) if total else 100.0,
            "actual": pasadas[-1] if pasadas else None, "siguiente": siguiente,
            "faltan": round(max(0.0, total - hechos), 1), "llego": hechos >= total, "sobrante": round(max(0.0, hechos - total), 1)}


def llegada(actividades: list, ruta_km: float, desde: date, descuento_km: float = 0.0) -> dict | None:
    """Recorre las actividades por fecha desde `desde` y encuentra la que cruza la meta. None si aún no llega.
    {fecha, km_al_cruzar (netos, con el descuento), sobrante (lo que pasó de la meta en esa actividad)}.
    Es una función de las actividades: llamarla otra vez da lo mismo (idempotente)."""
    acumulado = -(descuento_km or 0.0)
    for f, km in sorted((a for a in actividades if a[0] >= desde), key=lambda a: a[0]):
        acumulado += km
        if acumulado >= ruta_km - 1e-9:
            return {"fecha": f, "km_al_cruzar": round(acumulado, 3), "sobrante": round(max(0.0, acumulado - ruta_km), 3)}
    return None


def reparto(tramos: list, ruta_km: float) -> list:
    """Reparto del viaje de un grupo por persona. `tramos`: [{usuario_id, nombre, km, cerrado}] (varios por persona).
    Quien tiene algún tramo abierto lleva nombre y color; quien salió, se pausó o borró su cuenta queda en gris, sin nombre.
    Orden alfabético (grises al final); sin ranking. -> [{usuario_id, nombre, km, pct, gris}]"""
    por: dict = {}
    for t in tramos:
        p = por.setdefault(t.get("usuario_id"), {"usuario_id": t.get("usuario_id"), "nombre": t.get("nombre"), "km": 0.0, "abierto": False})
        p["km"] += max(0.0, t["km"])
        p["abierto"] = p["abierto"] or not t.get("cerrado")
    filas = []
    for p in por.values():
        gris = not p["abierto"] or p["usuario_id"] is None
        filas.append({"usuario_id": p["usuario_id"], "nombre": None if gris else p["nombre"], "km": round(p["km"], 1),
                      "pct": round(min(100.0, p["km"] / ruta_km * 100), 1) if ruta_km else 0.0, "gris": gris})
    filas.sort(key=lambda f: (f["gris"], (f["nombre"] or "").casefold(), f["usuario_id"] or 0))
    return filas


def ritmo_semanal(actividades: list, hoy: date, dias: int = 28) -> float:
    """Km por semana: lo de los últimos `dias` días (sin contar hoy hacia adelante) entre las semanas que caben."""
    ini = hoy - timedelta(days=dias - 1)
    return sum(km for f, km in actividades if ini <= f <= hoy) / (dias / 7)


def recomendada(rutas: list, km_semana: float, semanas: int = 6) -> str:
    """Id de la ruta que tomaría cerca de `semanas` semanas al ritmo dado. Sin ritmo (0), la más corta."""
    if not rutas:
        raise ValueError("sin rutas")
    if km_semana <= 0:
        return min(rutas, key=lambda r: r["km"])["id"]
    return min(rutas, key=lambda r: (abs(r["km"] / km_semana - semanas), r["km"]))["id"]
