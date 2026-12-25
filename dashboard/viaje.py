"""Tu viaje: cuentas puras (sin I/O ni reloj). Las rutas vienen de `viaje/<pais>.yaml`; los km, de `web/viaje_km.py`.
Las actividades son listas de (fecha, km) ordenables por fecha."""
import math
from datetime import date, timedelta

SENTIDOS = ("ida", "regreso")   # nulo en la base = ida. («vuelta» es otra cosa: una ruta completada una vez, `vueltas`)


CERCA_LUGARES = 9      # una ruta con tantos lugares (inicio incluido) o más y ...
CERCA_EXTENSION_KM = 130   # ... tanta extensión (el lado mayor de su cuadro, en km) abre el mapa acercado
CERCA_ANCHO_KM = 100   # lo ancho que se ve acercado
DRAG_REACH_KM = 22   # how far from the route line the middle of the close view can be dragged (twin in site/viaje_mapa.js)


def abre_cerca(inicio: dict, ruta: dict) -> dict | None:
    """¿El mapa de esta ruta abre acercado al monito? Solo si se amontonaría: muchos lugares y mucha extensión (el Camino sí; las rutas
    cortas o de pocas paradas, no). -> {ancho_km} o None. Acercado se arrastra hacia cualquier lado, cerca de la ruta."""
    pts = [(inicio["lon"], inicio["lat"])] + [(q["lon"], q["lat"]) for q in ruta["paradas"]]
    ancho = (max(a for a, _ in pts) - min(a for a, _ in pts)) * math.cos(math.radians(inicio["lat"])) * 111.32
    alto = (max(b for _, b in pts) - min(b for _, b in pts)) * 111.32
    if len(pts) < CERCA_LUGARES or max(ancho, alto) < CERCA_EXTENSION_KM:
        return None
    return {"ancho_km": CERCA_ANCHO_KM}


def nombres_visibles(ruta: dict, km: float, sentido: str = "ida") -> list:
    """Qué lugares de la ruta llevan su nombre a la vista en el mapa: el inicio, el destino de esta ruta y, con la ruta en curso (0 < km < total),
    el último pasado y el siguiente. Los índices son los del trazo de ida: 0 = inicio, i = la parada i-ésima (`paradas[i-1]`), aun en el regreso
    (ahí `km` se cuenta desde el destino). Los demás lugares van con punto y dibujo; su nombre sale al tocarlos."""
    ks = [0.0] + [q["km"] for q in ruta["paradas"]]
    n, total = len(ks) - 1, ks[-1]
    vistos = {0, n}
    if 0 < km < total:
        if sentido == "regreso":
            pasado = min(i for i in range(n + 1) if ks[i] >= total - km - 1e-6)
            vistos |= {pasado, pasado - 1}
        else:
            pasado = max(i for i in range(n + 1) if ks[i] <= km + 1e-6)
            vistos |= {pasado, pasado + 1}
    return sorted(i for i in vistos if 0 <= i <= n)


def km_tramo(actividades: list, desde: date, descuento_km: float = 0.0, km_fijo: float | None = None) -> float:
    """Km de un tramo: `km_fijo` si ya se cerró; si no, lo hecho desde `desde` menos `descuento_km`, nunca menos de 0."""
    if km_fijo is not None:
        return float(km_fijo)
    return max(0.0, sum(km for f, km in actividades if f >= desde) - (descuento_km or 0.0))


def descuento_vigente(actividades: list, desde: date, descuento_km: float, abierto: date | None) -> float:
    """The part of a tramo's carried discount that could really have been spent: never more than what was done between `desde` and the day it
    was opened (`abierto`, inclusive). If an activity that had crossed a finish line is later corrected or deleted, the stored discount sits
    above what exists and would eat the new km until it is reached; this trims it. Without `abierto` (unknown): as stored."""
    descuento = descuento_km or 0.0
    if not descuento or abierto is None:
        return descuento
    return min(descuento, sum(km for f, km in actividades if desde <= f <= abierto))


def sin_previo(actividades: list, desde: date, previo_km: float | None = None) -> list:
    """Las actividades sin lo del día `desde` que ya estaba hecho al abrir el tramo (`previo_km`): se quita solo de ese día, así borrar
    después una de esas corridas no se come lo que venga."""
    if not previo_km:
        return actividades
    del_dia = eventos_netos([a for a in actividades if a[0] == desde], desde, previo_km)
    return del_dia + [a for a in actividades if a[0] != desde]


def siguiente_tramo(ant, hoy: date, previo_hoy: float | None = None, descuento_ant: float | None = None) -> tuple[date, float, float | None]:
    """(desde, descuento_km, previo_km) de un tramo nuevo. Con tramo anterior `ant` (ya con su `km_fijo`) sigue su `desde` y su descuento
    (`descuento_ant`, el vigente; si no, el guardado) más lo ya gastado, y su `previo_km`; sin él empieza `hoy`, sin descuento y con
    `previo_hoy` (lo ya hecho hoy)."""
    if ant is not None:
        descuento = ant.descuento_km if descuento_ant is None else descuento_ant
        return ant.desde, (descuento or 0.0) + (ant.km_fijo or 0.0), ant.previo_km
    return hoy, 0.0, previo_hoy


def tope_sobrante(sobrante: float, ruta_km: float, previos: float = 0.0) -> tuple[float, float]:
    """(usado, retenido) of the leftover km when a route is chosen: a route is never completed by leftovers alone, so at least
    `max(1 km, 10 % of the route)` must still be walked after choosing. What does not fit is kept (never lost) for the next route."""
    sobrante = max(0.0, sobrante or 0.0)
    tope = max(0.0, ruta_km - (previos or 0.0) - max(1.0, 0.1 * ruta_km))
    usado = min(sobrante, tope)
    return round(usado, 3), round(sobrante - usado, 3)


def previos(km_fijos: list, ruta_km: float, largos: list | None = None) -> float:
    """Km ya hechos en una ruta por tramos cerrados (en orden): al llegar a `ruta_km` (±0.01) la ruta se completó y se vuelve a 0.
    `largos` (uno por tramo, mismo orden): el largo que tenía el viaje de cada tramo; sin él, `ruta_km` para todos."""
    acumulado = 0.0
    for i, km in enumerate(km_fijos):
        acumulado += max(0.0, km or 0.0)
        if acumulado >= (ruta_km if largos is None else largos[i]) - 0.01:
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
        filas.append({"usuario_id": p["usuario_id"], "nombre": None if gris else p["nombre"], "km": round(p["km"], 1), "bruto": p["km"],
                      "pct": round(min(100.0, p["km"] / ruta_km * 100), 1) if ruta_km else 0.0, "gris": gris})
    filas.sort(key=lambda f: (f["gris"], (f["nombre"] or "").casefold(), f["usuario_id"] or 0))
    return filas


def peloton(filas: list, maximo: int = 6, en_mapa: int = 6) -> tuple[list, int]:
    """Quiénes corren por un grupo. `filas`: quienes comparten, en orden alfabético: [{km, yo, foto?, ...}]. Orden de turno: tú siempre
    (aunque lleves 0 km); luego más km (redondeados a 1 decimal; menos de 1 km cuenta como 0, comparado antes de redondear); en empate,
    quien tiene foto; luego el orden alfabético. Los primeros `maximo` salen, cada uno con su `turno` (0..n-1) y `mapa` (turno < `en_mapa`).
    -> (los elegidos en el orden de `filas`, nunca por km: no es una clasificación; cuántos hay en total)."""
    lleva = lambda f: round(f["km"], 1) if f["km"] >= 1.0 else 0.0   # noqa: E731
    orden = sorted(range(len(filas)), key=lambda i: (not filas[i]["yo"], -lleva(filas[i]), not bool(filas[i].get("foto")), i))
    turno = {i: n for n, i in enumerate(orden[:maximo])}
    return [{**f, "mapa": turno[i] < en_mapa, "turno": turno[i]} for i, f in enumerate(filas) if i in turno], len(filas)


def ritmo_semanal(actividades: list, hoy: date, dias: int = 28) -> float:
    """Km por semana: lo de los últimos `dias` días (sin contar hoy hacia adelante) entre las semanas que caben."""
    ini = hoy - timedelta(days=dias - 1)
    return sum(km for f, km in actividades if ini <= f <= hoy) / (dias / 7)


MIN_DIAS_RITMO = 3   # active days a pace needs before it is quoted as «unos 10 meses»


def ritmo_para_texto(listas: list, hoy: date, dias: int = 28) -> float:
    """The weekly pace to quote as a duration: the people's km in the window per week of use, or 0 (say nothing) while the window
    holds fewer than MIN_DIAS_RITMO distinct active days: one walk spread over four weeks would claim «unos 10 meses» for a brand-new group."""
    ini = hoy - timedelta(days=dias - 1)
    activos = {f for acts in listas for f, km in acts if ini <= f <= hoy and km > 0}
    if len(activos) < MIN_DIAS_RITMO:
        return 0.0
    # A newcomer's km are spread over the days since the first active day (at least one week), not over the whole window:
    # 20 km in a first week is 20 km a week, not 5.
    desde = max(7, (hoy - min(activos)).days + 1)
    return sum(km for acts in listas for f, km in acts if ini <= f <= hoy) / (min(desde, dias) / 7)


RITMO_DEFECTO_PERSONA = 5.0   # km per week assumed for a member with no recent activity (a gentle walker)


def ritmo_de_grupo(ritmos: list) -> float:
    """Weekly km of a group, for the recommended route only: the sum of the members' recent weekly km, and a member with none counts
    `RITMO_DEFECTO_PERSONA`, so a group of three never gets the shortest route a lone beginner would. No members counts as one."""
    if not ritmos:
        return RITMO_DEFECTO_PERSONA
    return sum(r if r > 0 else RITMO_DEFECTO_PERSONA for r in ritmos)


def recomendada(rutas: list, km_semana: float, semanas: int = 6) -> str:
    """Id de la ruta que tomaría cerca de `semanas` semanas al ritmo dado. Sin ritmo (0), la más corta."""
    if not rutas:
        raise ValueError("sin rutas")
    if km_semana <= 0:
        return min(rutas, key=lambda r: r["km"])["id"]
    return min(rutas, key=lambda r: (abs(r["km"] / km_semana - semanas), r["km"]))["id"]


def mas_larga_que_cabe(rutas: list, km_semana_real: float, semanas: int = 6) -> str | None:
    """After finishing a route: the id of the LONGEST of `rutas` that the real recent pace (km a week of the last 28 days) finishes in `semanas`
    weeks or less; when none fits (a slow group, a walking family), the shortest. None without real pace data (<= 0): the caller keeps its rule."""
    if not rutas or km_semana_real <= 0:
        return None
    caben = [r for r in rutas if r["km"] / km_semana_real <= semanas + 1e-9]
    return max(caben, key=lambda r: r["km"])["id"] if caben else min(rutas, key=lambda r: r["km"])["id"]


def eventos_netos(actividades: list, desde: date, descuento_km: float = 0.0) -> list:
    """Las actividades de un tramo (fecha >= `desde`, en orden) sin los primeros `descuento_km`: lo que de verdad suma el tramo.
    La que cae a medias se recorta. Su suma es `km_tramo` sin cerrar."""
    resto = descuento_km or 0.0
    salida = []
    for f, km in sorted((a for a in actividades if a[0] >= desde), key=lambda a: a[0]):
        quitar = min(km, resto)
        resto -= quitar
        if km - quitar > 1e-9:
            salida.append((f, km - quitar))
    return salida


def llegada_grupo(fijos_km: float, eventos: list, ruta_km: float) -> dict | None:
    """Llegada de un viaje de grupo. `fijos_km` = lo ya fijado en la ruta; `eventos` = [(fecha, orden, tramo, km)] de todos los tramos
    abiertos (km netos). Se recorren por fecha (y, el mismo día, por `orden`: el usuario) y cuenta la que cruza la meta, recortada para
    que la suma sea exactamente la ruta; las posteriores no cuentan. Los km de un día anterior al cruce van antes por ser de fecha menor.
    -> {fecha (None si la meta ya estaba cubierta por lo fijo), aportes {tramo: km}} o None si aún no llega. Determinista."""
    acumulado = fijos_km
    aportes: dict = {}
    if acumulado >= ruta_km - 1e-9:
        return {"fecha": None, "aportes": aportes}
    for f, _orden, tramo, km in sorted(eventos, key=lambda e: (e[0], e[1])):
        if acumulado + km >= ruta_km - 1e-9:
            aportes[tramo] = aportes.get(tramo, 0.0) + (ruta_km - acumulado)
            ajuste = round(ruta_km - fijos_km, 3) - sum(round(x, 3) for x in aportes.values())
            aportes = {t: round(x, 3) for t, x in aportes.items()}
            aportes[tramo] = round(aportes[tramo] + ajuste, 3)   # que la suma sea exacta pese al redondeo
            return {"fecha": f, "aportes": aportes}
        acumulado += km
        aportes[tramo] = aportes.get(tramo, 0.0) + km
    return None


def redondear_reparto(valores: list, total: float, decimales: int = 1) -> list:
    """Redondea `valores` (>= 0) a `decimales` de modo que sumen exactamente `total` (redondeado; el método del mayor resto).
    Si la suma real no llega a `total` no inventa nada: redondea cada uno sin más."""
    f = 10 ** decimales
    objetivo = round(total * f)
    base = [int(x * f + 1e-9) for x in valores]
    if abs(sum(valores) - total) > 1.0 / f:
        return [round(x, decimales) for x in valores]
    faltan = objetivo - sum(base)
    orden = sorted(range(len(valores)), key=lambda i: (-(valores[i] * f - base[i]), i))
    for i in orden[:max(0, faltan)]:
        base[i] += 1
    return [b / f for b in base]


def tiene_regreso(inicio_id: str, ruta: dict) -> bool:
    """Las rutas de vuelta completa (acaban donde empiezan) no tienen regreso."""
    return ruta["paradas"][-1]["id"] != inicio_id


def al_reves(inicio: dict, ruta: dict) -> tuple[dict, dict]:
    """La ruta vista en su regreso: (salida, ruta). Sale del destino, pasa por los lugares en orden contrario y termina en `inicio`;
    los km se cuentan desde la salida nueva, la ruta mide lo mismo y se llama como el lugar al que se regresa."""
    total = ruta["km"]
    paradas = [{**p, "km": round(total - p["km"], 3)} for p in reversed(ruta["paradas"][:-1])] + [{**inicio, "km": total}]
    return {**ruta["paradas"][-1], "km": 0}, {**ruta, "nombre": inicio["nombre"], "paradas": paradas}


def corredor(inicio: dict, ruta: dict, km: float, sentido: str = "ida") -> tuple[float, str]:
    """Dónde se pinta el corredor y hacia dónde mira, con `km` avanzados en ese sentido. -> (pos, mira): `pos` va de 0 a 1 sobre el trazo
    de `inicio` al destino (en el regreso, 1 − avance); `mira` es «der» o «izq» según vaya al este o al oeste en el tramo que recorre."""
    total = ruta["km"]
    pos = min(1.0, max(0.0, km / total)) if total else 1.0
    if sentido == "regreso":
        pos = 1.0 - pos
    puntos = [(0.0, inicio["lon"])] + [(p["km"], p["lon"]) for p in ruta["paradas"]]
    tramos = list(zip(puntos, puntos[1:]))
    en = pos * total
    if sentido == "regreso":   # avanza hacia el km 0: el tramo que tiene por delante es el que empieza antes de donde va
        a, b = next((t for t in reversed(tramos) if t[0][0] < en - 1e-6), tramos[0])
        a, b = b, a
    else:
        a, b = next((t for t in tramos if t[1][0] > en + 1e-6), tramos[-1])
    return round(pos, 4), "der" if b[1] >= a[1] else "izq"


def escenas(inicio_id: str, destino_id: str, inscrita: bool, terminada: bool, sentido: str = "ida") -> dict:
    """Las escenas desbloqueadas de una ruta, por su id: la de salida (la ciudad de salida) al inscribirse y la de llegada (el destino)
    al terminarla. En el regreso se sale del destino y se llega al inicio, e `inscrita` y `terminada` son las del regreso.
    Las bloqueadas no salen."""
    if sentido == "regreso":
        inicio_id, destino_id = destino_id, inicio_id
    out = {}
    if inscrita or terminada:
        out["salida"] = f"salida-{inicio_id}"
    if terminada:
        out["llegada"] = f"llegada-{destino_id}"
    return out


def estado_hueco(inscrita: bool, con_sello: bool) -> str:
    """Un hueco del pasaporte: `candado` (sin inscribirse), `en_camino` (inscrito) o `sello` (ruta terminada)."""
    return "sello" if con_sello else "en_camino" if inscrita else "candado"


def eventos_de_tramo(actividades: list, desde: date, descuento_km: float = 0.0, km_fijo: float | None = None) -> list:
    """[(fecha, km)] de lo que sumó un tramo. Abierto (`km_fijo` None): sus `eventos_netos`. Cerrado: solo los primeros `km_fijo`; lo que
    las corridas guardadas ya no explican (se borraron, o la cuenta) va al principio sin fecha (None)."""
    eventos = eventos_netos(actividades, desde, descuento_km)
    if km_fijo is None:
        return eventos
    salida, resto = [], km_fijo
    for f, km in eventos:
        if resto <= 1e-9:
            break
        salida.append((f, min(km, resto)))
        resto -= salida[-1][1]
    if resto > 0.01 or (resto > 1e-9 and not salida):
        salida.insert(0, (None, resto))
    elif resto > 1e-9:   # puro redondeo de `km_fijo`
        salida[-1] = (salida[-1][0], salida[-1][1] + resto)
    return salida


def vueltas(tramos: list, ruta_km: float, largo=None) -> list:
    """Los tramos de una misma ruta (en orden, con `cerrado` y `km_fijo`) separados por vuelta: al completar la ruta con lo fijo
    (la misma tolerancia de `previos`) empieza otra. `largo(tramo)`: lo que mide el viaje de ese tramo; sin él, `ruta_km`."""
    salida, vuelta, acumulado = [], [], 0.0
    for t in tramos:
        vuelta.append(t)
        if t.cerrado:
            acumulado += max(0.0, t.km_fijo or 0.0)
        if acumulado >= (ruta_km if largo is None else largo(t)) - 0.01:
            salida.append(vuelta)
            vuelta, acumulado = [], 0.0
    return salida + [vuelta] if vuelta else salida


def pasos_por_lugar(paradas: list, aportes: list, presentes: list = ()) -> list:
    """Cuándo se pasó por cada lugar en una vuelta. `aportes` = [(fecha|None, persona|None, km)] de todos sus tramos; se recorren por fecha
    (lo sin fecha, primero). `presentes` = [(persona, desde)]: quienes siguen en el viaje (tramo abierto) desde esa fecha, aunque lleven 0 km.
    -> [(id del lugar, fecha de la actividad que lo cruzó, [personas que aportaron a esa fecha o ya estaban presentes])]. Sin mínimo de km.
    Un lugar cruzado por km sin fecha no sale."""
    orden = sorted(aportes, key=lambda a: (a[0] or date.min, a[1] or 0))
    salida, acumulado, i = [], 0.0, 0
    for fecha, _, km in orden:
        acumulado += km
        while i < len(paradas) and paradas[i]["km"] <= acumulado + 1e-6:
            if fecha is not None:
                por: dict = {}
                for f, quien, k in orden:
                    if quien is not None and (f is None or f <= fecha):
                        por[quien] = por.get(quien, 0.0) + k
                quienes = set(por) | {q for q, desde in presentes if desde <= fecha}
                salida.append((paradas[i]["id"], fecha, sorted(quienes)))
            i += 1
    return salida


def rutas_que_completa(rutas: list, ruta: dict, lugar_id: str) -> list:
    """Qué rutas se completan al pasar por `lugar_id` yendo por `ruta` (en ida): las otras `rutas` del mismo país cuyo destino es ese lugar y
    cuyo largo ya se recorrió al llegar a él (el lugar queda a `km` o más de la salida; todas salen del mismo inicio), solo de la
    misma versión (caminando se completan rutas de caminata, nunca las de correr). Una ruta no se completa a sí misma (eso es su llegada). -> ids, en el orden de `rutas`."""
    lugar = next((p for p in ruta["paradas"] if p["id"] == lugar_id), None)
    if lugar is None:
        return []
    return [r["id"] for r in rutas if r["id"] != ruta["id"] and bool(r.get("caminata")) == bool(ruta.get("caminata")) and r["paradas"] and r["paradas"][-1]["id"] == lugar_id
            and lugar.get("km_base", lugar["km"]) + 1e-6 >= r.get("km_base", r["km"])]   # walking routes compare their running km


# ---- Map life layout (docs/PLAN_MAPA.md): which of the country's extras each route map shows. Mirrors the projection of site/viaje_mapa.js ----
MAP_W, MAP_H = 400, 390   # the map frame (W and H of the site)
MARGINS_ROUTE = (66, 84, 50)   # [mx, my, lower] of a single route (`proyDe`)
CHIPS_H = 64   # the chips cover this much of the top of the frame
CLOSE_BUTTON = (290, 345, 400, 390)   # bottom right corner of the long routes («Ver todo» / «Acercar»)
CENTER_BUTTON = (328, 245, 400, 390)   # only in the close view: the «center» button above that pill
# drawing id -> (width, height) in map units at scale 1 of the drawing together with its reaction «stage», anchored at its feet
DRAWING_BOXES = {
    "flamingos": (40, 30), "jaguar": (40, 30), "hacienda": (46, 36), "train": (48, 28), "toh": (26, 32), "hammock": (40, 28),
    "cochinita": (34, 34), "turtle": (34, 30), "whaleshark": (46, 30), "pirates": (40, 40), "ceiba": (38, 46), "melipona": (28, 30),
    "alux": (24, 34), "chicxulub": (36, 48),
    "cow": (34, 28), "tulips": (40, 30), "bike": (32, 30), "houseboat": (38, 28), "cheese_market": (34, 32), "clogs": (30, 24),
    "heron": (26, 36), "stroopwafel": (34, 34), "dike_sheep": (40, 28), "skutsje": (38, 40), "greenhouse": (40, 30), "barrier": (46, 30),
    "dike_boy": (28, 34), "kabouter": (24, 32),
    "horreo": (38, 34), "bell_cow": (34, 30), "arrow": (28, 32), "pilgrim": (30, 32), "chestnut": (38, 42), "queimada": (30, 34),
    "cruceiro": (24, 40), "cider": (30, 40), "hospital": (42, 32), "asturcon": (42, 32), "wolf": (30, 30), "meiga": (34, 44),
    "trasgu": (24, 32),
}


def map_projection(start: dict, stops: list):
    """(lon, lat) -> map frame of a single route: the `proy` of site/viaje_mapa.js."""
    squeeze = math.cos(math.radians(start["lat"]))
    points = [start, *stops]
    xs = [q["lon"] * squeeze for q in points]
    ys = [-q["lat"] for q in points]
    mx, my, lower = MARGINS_ROUTE
    scale = min((MAP_W - 2 * mx) / max(max(xs) - min(xs), 0.05), (MAP_H - 2 * my) / max(max(ys) - min(ys), 0.05))
    cx, cy = (min(xs) + max(xs)) / 2, (min(ys) + max(ys)) / 2
    return lambda lon, lat: (MAP_W / 2 + (lon * squeeze - cx) * scale, MAP_H / 2 + lower + (-lat - cy) * scale)


def map_zoom(start: dict, stops: list, width_km: float) -> float:
    """How many times the close view zooms in (`zoomDe` of the site)."""
    project = map_projection(start, stops)
    degrees = width_km / (111.32 * math.cos(math.radians(start["lat"])))
    units = degrees * (project(start["lon"] + 1, start["lat"])[0] - project(start["lon"], start["lat"])[0])
    return max(1.0, MAP_W / units) if units > 0 else 1.0


def route_curve(places: list, steps: int = 10) -> list:
    """The curved line through `places` (map points), as `camino` of the site draws it (Catmull-Rom)."""
    controls = [places[0]]
    for i, (a, b) in enumerate(zip(places, places[1:])):
        dx, dy = b[0] - a[0], b[1] - a[1]
        for along, offset in ((0.3, 0.1), (0.68, -0.09)):
            offset *= -1 if i % 2 else 1
            controls.append((a[0] + dx * along - dy * offset, a[1] + dy * along + dx * offset))
        controls.append(b)
    at = lambda i: controls[max(0, min(len(controls) - 1, i))]
    out = []
    for i in range(len(controls) - 1):
        p0, p1, p2, p3 = at(i - 1), at(i), at(i + 1), at(i + 2)
        for k in range(steps):
            t = k / steps
            out.append(tuple(0.5 * (2 * p1[j] + (p2[j] - p0[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t * t
                                    + (3 * p1[j] - p0[j] - 3 * p2[j] + p3[j]) * t * t * t) for j in (0, 1)))
    out.append(controls[-1])
    return out


def _overlap(a: tuple, b: tuple) -> bool:
    """Boxes (x0, y0, x1, y1)."""
    return a[0] < b[2] and a[2] > b[0] and a[1] < b[3] and a[3] > b[1]


def _place_boxes(names: list, points: list, big: int, small_scale: float, u: float) -> list:
    """What each route place takes: its drawing (`drawingScale` of the site), its dot and the spot of its name under the dot."""
    boxes = []
    for i, (name, (x, y)) in enumerate(zip(names, points)):
        s = (1.15 if i == big else small_scale) * u
        boxes.append((x - 27 * s, y - 7 * u - 51 * s, x + 27 * s, y - 7 * u + 2 * s))
        boxes.append((x - 8 * u, y - 8 * u, x + 8 * u, y + 8 * u))
        width = (len(name) + 6) * 6.4 * u   # +6: « · 000»; fixed so the walking version (other km) gets the same map
        cx = min(max(x, width / 2 + 5), MAP_W - width / 2 - 5)
        boxes.append((cx - width / 2, y + 9 * u, cx + width / 2, y + 24 * u))
    return boxes


def _fit(items: list, points: list, obstacles: list, line: list, area: tuple, u: float, reach: float | None = None) -> list:
    """Indices of the items that fit: inside `area` and off the places, the line and the items already taken. The first one wins a spot, in
    priority (list) order or, with `reach` (close view), the closest to the line, and only if the window can get to it (`_can_be_seen`)."""
    taken, out = list(obstacles), []
    margin = 4 * u
    order = range(len(items))
    if reach is not None:
        order = sorted(order, key=lambda i: _line_distance(line, *points[i]))
    for i in order:
        item, (x, y) = items[i], points[i]
        width, height = DRAWING_BOXES[item["dibujo"]]
        box = (x - width / 2 * u, y - height * u, x + width / 2 * u, y + 2 * u)
        if box[0] < area[0] or box[1] < area[1] or box[2] > area[2] or box[3] > area[3]:
            continue
        if reach is not None and not _can_be_seen(box, line, u, reach):
            continue
        if any(_overlap(box, other) for other in taken):
            continue
        if any(box[0] - margin < px < box[2] + margin and box[1] - margin < py < box[3] + margin for px, py in line):
            continue
        taken.append(box)
        out.append(i)
    return sorted(out)


def _line_distance(line: list, x: float, y: float) -> float:
    return min(math.hypot(px - x, py - y) for px, py in line)


def _can_be_seen(box: tuple, line: list, u: float, reach: float) -> bool:
    """Can the close view be dragged so that `box` is whole in it, clear of the chips? Some middle of the free part of the window has to
    hold the box, keep the window in the frame and be within `reach` of the line (`ponerVB` of the site)."""
    half_w, half_free = MAP_W * u / 2, (MAP_H - CHIPS_H) * u / 2
    x0 = max(box[2] - half_w, half_w)
    x1 = min(box[0] + half_w, MAP_W - half_w)
    y0 = max(box[3] - half_free, (MAP_H + CHIPS_H) * u / 2)
    y1 = min(box[1] + half_free, MAP_H - half_free)
    if x0 > x1 or y0 > y1:
        return False
    return any(math.hypot(px - min(max(px, x0), x1), py - min(max(py, y0), y1)) <= reach for px, py in line)


def life_on_map(start: dict, route: dict, items: list, direction: str = "ida") -> dict:
    """Which extras (`mapa.vida`, in priority order) the map of this route shows, as indices: `vida` in the whole-route view and, only for
    routes that open close up (`abre_cerca`), `vida_cerca` in the close view. The goal of the direction has the bigger drawing."""
    stops = route["paradas"]
    project = map_projection(start, stops)
    points = [project(q["lon"], q["lat"]) for q in (start, *stops)]
    names = [q["nombre"] for q in (start, *stops)]
    line = route_curve(points)
    at = [project(x["lon"], x["lat"]) for x in items]
    big = 0 if direction == "regreso" else len(stops)
    near = abre_cerca(start, route)
    whole = (2.0, float(CHIPS_H), MAP_W - 2.0, MAP_H - 2.0)
    corner = [CLOSE_BUTTON] if near else []
    boxes = _place_boxes(names, points, big, 0.55 if near else 0.82, 1.0)
    out = {"vida": _fit(items, at, boxes + corner, line, whole, 1.0)}
    z = map_zoom(start, stops, near["ancho_km"]) if near else 1.0
    if z > 1.2:   # the site only offers the close view from here on
        u = 1 / z
        # the window is dragged near the route and inside the frame; the chips at the top and the buttons' corner stay over it
        reachable = (2 * u, CHIPS_H * u, MAP_W - 2 * u, MAP_H - 2 * u)
        reach = DRAG_REACH_KM / near["ancho_km"] * MAP_W * u
        buttons = [(MAP_W - (MAP_W - x0) * u, MAP_H - (MAP_H - y0) * u, MAP_W, MAP_H) for x0, y0, _, _ in (CLOSE_BUTTON, CENTER_BUTTON)]
        out["vida_cerca"] = _fit(items, at, _place_boxes(names, points, big, 0.82, u) + buttons, line, reachable, u, reach)
    return out
