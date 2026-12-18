"""Salidas con GPS (app nativa): de los puntos crudos a distancia, tiempo en movimiento, ritmo y tipo. Puro, sin I/O.

Entrada: `puntos` = [[t_ms_desde_inicio, lat, lon, precision_m, alt_m_o_null], ...] y `pausas` = [[t0_ms, t1_ms], ...]
(mismo reloj: ms desde el inicio). Contrato: docs/REQUISITOS_NATIVA.md §8."""
import math
from datetime import datetime

PRECISION_MAX_M = 30        # puntos con peor precisión se descartan
VELOCIDAD_MAX_MS = 12       # más rápido que esto entre dos puntos es un salto imposible
PARADO_MS = 0.5             # por debajo de esta velocidad se está parado
PARADO_MIN_S = 10           # un rato parado solo se descuenta si dura más que esto
VENTANA_S = 30              # ventanas para decidir caminata o corrida
RITMO_CORRER_S_KM = 540     # 9:00 min/km
FRACCION_CORRER = 0.20
R_TIERRA_M = 6371008.8


def haversine(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Metros entre dos coordenadas."""
    p1, p2 = math.radians(lat1), math.radians(lat2)
    a = math.sin((p2 - p1) / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(math.radians(lon2 - lon1) / 2) ** 2
    return 2 * R_TIERRA_M * math.asin(min(1.0, math.sqrt(a)))


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def puntos_buenos(puntos: list) -> list[tuple[float, float, float]]:
    """[(t_s, lat, lon)] ordenados, sin puntos malformados, de mala precisión ni saltos imposibles (contra el último bueno)."""
    crudos = []
    for p in puntos or []:
        if not isinstance(p, (list, tuple)) or len(p) < 4 or not all(_num(p[i]) for i in range(4)):
            continue
        t, lat, lon, prec = p[0], p[1], p[2], p[3]
        if not (-90 <= lat <= 90 and -180 <= lon <= 180) or prec < 0 or prec > PRECISION_MAX_M:
            continue
        crudos.append((t / 1000, lat, lon))
    crudos.sort(key=lambda x: x[0])
    buenos: list[tuple[float, float, float]] = []
    for t, lat, lon in crudos:
        if buenos:
            t0, la0, lo0 = buenos[-1]
            dt = t - t0
            if dt <= 0 or haversine(la0, lo0, lat, lon) / dt > VELOCIDAD_MAX_MS:
                continue
        buenos.append((t, lat, lon))
    return buenos


def _fuera_de_pausas(t0: float, t1: float, pausas: list) -> float:
    """Segundos de [t0, t1] que no caen en una pausa (pausas en ms)."""
    dentro = 0.0
    for p in pausas or []:
        if isinstance(p, (list, tuple)) and len(p) == 2 and _num(p[0]) and _num(p[1]):
            dentro += max(0.0, min(t1, p[1] / 1000) - max(t0, p[0] / 1000))
    return max(0.0, (t1 - t0) - dentro)


def pausa_total_s(pausas: list, desde_s: float, hasta_s: float) -> float:
    return (hasta_s - desde_s) - _fuera_de_pausas(desde_s, hasta_s, pausas)


def analizar(puntos: list, pausas: list | None = None, total_s: float | None = None) -> dict:
    """{distancia_m, duracion_s, movimiento_s, ritmo_s_km, tipo, puntos}.
    `duracion_s`: tiempo total sin pausas (`total_s` = fin - inicio; sin él, del primer al último punto bueno).
    `movimiento_s`: lo anterior sin los ratos parados (> 10 s a menos de 0.5 m/s). `puntos` = cuántos puntos buenos quedaron."""
    pausas = pausas or []
    pts = puntos_buenos(puntos)
    total = total_s if total_s is not None else (pts[-1][0] - pts[0][0] if len(pts) > 1 else 0.0)
    duracion = _fuera_de_pausas(0.0, max(0.0, total), pausas)
    # tramos entre puntos: (segundos fuera de pausa, metros prorrateados, parado)
    tramos: list[list] = []
    for (ta, la, loa), (tb, lb, lob) in zip(pts, pts[1:]):
        dt = tb - ta
        efectivo = _fuera_de_pausas(ta, tb, pausas)
        if efectivo <= 0:
            continue
        d = haversine(la, loa, lb, lob) * efectivo / dt
        tramos.append([efectivo, d, d / efectivo < PARADO_MS])
    distancia = sum(t[1] for t in tramos)
    # los ratos parados seguidos que duran más de 10 s no cuentan como movimiento
    movimiento_tramos: list[tuple[float, float]] = []
    i = 0
    while i < len(tramos):
        if not tramos[i][2]:
            movimiento_tramos.append((tramos[i][0], tramos[i][1]))
            i += 1
            continue
        j = i
        while j < len(tramos) and tramos[j][2]:
            j += 1
        racha = tramos[i:j]
        if sum(t[0] for t in racha) <= PARADO_MIN_S:
            movimiento_tramos.extend((t[0], t[1]) for t in racha)
        i = j
    movimiento = sum(t for t, _ in movimiento_tramos)
    ritmo = round(movimiento / (distancia / 1000)) if distancia > 0 and movimiento > 0 else None
    return {"distancia_m": round(distancia), "duracion_s": round(duracion), "movimiento_s": round(movimiento),
            "ritmo_s_km": ritmo, "tipo": tipo_de(movimiento_tramos), "puntos": len(pts)}


def tipo_de(tramos: list[tuple[float, float]]) -> str:
    """«correr» si al menos el 20 % del tiempo en movimiento (en ventanas de ~30 s) fue más rápido que 9:00 min/km; si no, «caminar».
    `tramos` = [(segundos, metros)] en movimiento, en orden."""
    total = sum(t for t, _ in tramos)
    if total <= 0:
        return "caminar"
    rapido = 0.0
    t_v = d_v = 0.0
    for t, d in tramos:
        t_v += t
        d_v += d
        if t_v >= VENTANA_S:
            if d_v > 0 and t_v / (d_v / 1000) < RITMO_CORRER_S_KM:
                rapido += t_v
            t_v = d_v = 0.0
    if t_v > 0 and d_v > 0 and t_v / (d_v / 1000) < RITMO_CORRER_S_KM:
        rapido += t_v
    return "correr" if rapido / total >= FRACCION_CORRER else "caminar"


def fraccion_encimada(ini: datetime, fin: datetime, otro_ini: datetime, otro_fin: datetime) -> float:
    """Qué parte del intervalo [ini, fin] cae dentro de [otro_ini, otro_fin] (0 a 1). Todo en la misma zona."""
    dur = (fin - ini).total_seconds()
    if dur <= 0:
        return 0.0
    comun = (min(fin, otro_fin) - max(ini, otro_ini)).total_seconds()
    return max(0.0, min(1.0, comun / dur))
