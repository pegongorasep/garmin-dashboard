"""Zonas de FC, perfil de zonas Garmin, minutos por zona y FC máxima."""

from datetime import date, timedelta

from dashboard.i18n import tt
from dashboard.metricas.comun import ZONAS, categorias_intensas, classify, day_of, id_de


def zones(max_hr: float, rhr: float, pcts: list) -> list:
    """Zonas Karvonen: [(zona, piso, techo)]. El techo es el piso de la zona siguiente."""
    pisos = [round(rhr + p / 100 * (max_hr - rhr)) for p in pcts]
    techos = pisos[1:] + [round(max_hr)]
    return [(f"Z{i + 1}", pisos[i], techos[i]) for i in range(len(pcts))]


def tanaka(edad) -> int:
    """FC máxima estimada por edad (Tanaka): 208 − 0.7 × edad, redondeada. Sustituye a 220 − edad para todos."""
    return round(208 - 0.7 * edad)


METODOS_ZONAS = ("edad", "reserva", "manual")
EDAD_RANGO, FC_MAX_RANGO, FC_REPOSO_RANGO = (10, 99), (120, 230), (30, 110)


def _num(v):
    """Número (int/float, no bool) o None."""
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) else None


def validar_zonas(datos) -> dict:
    """Valida lo que una persona escribe para sus zonas: {metodo, edad, fc_max, fc_reposo, pisos}. Devuelve
    {campo: código de error} (vacío si todo está bien); solo revisa lo que el método pide. Códigos: `metodo`,
    `edad`, `fc_max`, `fc_reposo` (el rango del reposo, 30–110, ya queda bajo la máxima mínima de 120), `pisos` (5 números),
    `pisos_orden` (no crecen), `pisos_max` (alguno no queda bajo la máxima)."""
    d = datos if isinstance(datos, dict) else {}
    err = {}
    metodo = d.get("metodo")
    if metodo not in METODOS_ZONAS:
        return {"metodo": "metodo"}

    def fuera(v, rango):
        return _num(v) is None or not rango[0] <= v <= rango[1]

    if metodo == "edad":
        if fuera(d.get("edad"), EDAD_RANGO):
            err["edad"] = "edad"
        return err
    if fuera(d.get("fc_max"), FC_MAX_RANGO):
        err["fc_max"] = "fc_max"
    if metodo == "reserva":
        if fuera(d.get("fc_reposo"), FC_REPOSO_RANGO):
            err["fc_reposo"] = "fc_reposo"
        return err
    pisos = d.get("pisos")
    if not isinstance(pisos, (list, tuple)) or len(pisos) != 5 or any(_num(x) is None for x in pisos):
        err["pisos"] = "pisos"
    elif any(a >= b for a, b in zip(pisos, pisos[1:])):
        err["pisos"] = "pisos_orden"
    elif "fc_max" not in err and pisos[-1] >= d["fc_max"]:
        err["pisos"] = "pisos_max"
    return err


def normalizar_zonas(crudo, edad=None):
    """`perfil.zonas` de la config ya limpio ({metodo, fc_max, fc_reposo, pisos}) o None si falta o no sirve
    (un valor viejo o raro cae al default, nunca truena)."""
    if not isinstance(crudo, dict):
        return None
    d = {"metodo": crudo.get("metodo"), "edad": edad, "fc_max": crudo.get("fc_max"),
         "fc_reposo": crudo.get("fc_reposo"), "pisos": crudo.get("pisos")}
    if validar_zonas(d):
        return None
    return {"metodo": d["metodo"], "fc_max": d["fc_max"] if d["metodo"] != "edad" else None,
            "fc_reposo": d["fc_reposo"] if d["metodo"] == "reserva" else None,
            "pisos": [round(x) for x in d["pisos"]] if d["metodo"] == "manual" else None}


def fc_max_de_perfil(perfil, edad=None):
    """FC máxima que implica el método: Tanaka (edad), la escrita (reserva y manual); None si no hay perfil usable."""
    if not perfil:
        return None
    if perfil["metodo"] == "edad":
        return tanaka(edad) if _num(edad) is not None else None
    return perfil.get("fc_max")


def zonas_de_perfil(perfil, edad=None, pcts=(50, 60, 70, 80, 90)):
    """Zonas [(zona, piso, techo)] (forma de `zones`) del perfil elegido por la persona, o None si no sirve.
    Edad: % de la máxima (Tanaka). Reserva: Karvonen con su máxima y su reposo. Manual: sus 5 pisos y su máxima."""
    if not perfil or validar_zonas({**perfil, "edad": edad}):
        return None
    if perfil["metodo"] == "edad":
        return zones(tanaka(edad), 0, list(pcts))
    if perfil["metodo"] == "reserva":
        return zones(perfil["fc_max"], perfil["fc_reposo"], list(pcts))
    pisos = list(perfil["pisos"])
    techos = pisos[1:] + [round(perfil["fc_max"])]
    return [(f"Z{i + 1}", round(pisos[i]), techos[i]) for i in range(5)]


PCTS_DEFECTO_GARMIN = (50, 60, 70, 80, 90)   # los pisos de fábrica de Garmin (% de FC máx o de la reserva)


TOLERANCIA_DEFECTO_LPM = 2                  # cuánto puede diferir un piso del de fábrica y aun parecerlo (redondeos)


def perfil_zonas_garmin(hr_zones):
    """Perfil de zonas de FC que manda Garmin para correr (sport RUNNING; si no, DEFAULT) o None si falta o está
    incompleto: necesita FC máx y los 5 pisos numéricos, crecientes y bajo la máxima."""
    perfiles = [p for p in (hr_zones if isinstance(hr_zones, list) else [hr_zones or {}]) if isinstance(p, dict)]
    for sport in ("RUNNING", "DEFAULT"):
        for p in perfiles:
            if p.get("sport") != sport:
                continue
            pisos = [p.get(f"zone{i}Floor") for i in range(1, 6)]
            mx = p.get("maxHeartRateUsed")
            nums = pisos + [mx]
            if all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in nums) \
                    and all(a < b for a, b in zip(pisos, pisos[1:])) and pisos[-1] < mx:
                return p
    return None


def zonas_garmin(hr_zones):
    """Zonas [(zona, piso, techo)] de Garmin, con la forma de `zones`; None si no hay perfil usable."""
    p = perfil_zonas_garmin(hr_zones)
    if p is None:
        return None
    pisos = [round(p[f"zone{i}Floor"]) for i in range(1, 6)]
    techos = pisos[1:] + [round(p["maxHeartRateUsed"])]
    return [(f"Z{i + 1}", pisos[i], techos[i]) for i in range(5)]


def zonas_de_fabrica(hr_zones) -> bool:
    """True si los pisos de Garmin parecen los de fábrica (50/60/70/80/90 % de la FC máx o de la reserva, ±2 lpm):
    la persona no ha configurado sus zonas en Garmin Connect."""
    p = perfil_zonas_garmin(hr_zones)
    if p is None:
        return False
    mx, rest = p["maxHeartRateUsed"], p.get("restingHeartRateUsed")
    pisos = [p[f"zone{i}Floor"] for i in range(1, 6)]
    bases = [(0, mx)] + ([(rest, mx)] if isinstance(rest, (int, float)) and not isinstance(rest, bool) else [])
    return any(all(abs(piso - (b0 + pct / 100 * (b1 - b0))) <= TOLERANCIA_DEFECTO_LPM
                   for piso, pct in zip(pisos, PCTS_DEFECTO_GARMIN)) for b0, b1 in bases)


def zone_minutes(activity: dict) -> dict:
    """Minutos en Z1..Z5. Z0 (duración − suma) no se devuelve."""
    return {z: (activity.get(f"hrTimeInZone_{i + 1}") or 0) / 60 for i, z in enumerate(ZONAS)}


def pulso_de_detalle(detalle: dict):
    """Sensor de pulso de una actividad según el detalle de Garmin: "banda" si hay un sensor de FC externo
    (ANT+ HEART_RATE o BLE), "muñeca" si hay metadatos sin sensor; None si el detalle no trae metadatos.
    Solo el tipo derivado: nunca serie, sku, fabricante ni versión."""
    meta = (detalle or {}).get("metadataDTO")
    if not isinstance(meta, dict) or "sensors" not in meta:
        return None
    for s in meta.get("sensors") or []:
        tipo = str(s.get("antplusDeviceType") or "").upper()
        if tipo == "HEART_RATE" or (str(s.get("sourceType") or "").upper() == "BLUETOOTH_LE" and "HEART" in tipo):
            return "banda"
    return "muñeca"


def pulso_de(activity: dict, details: dict, config: dict) -> str:
    """"banda" o "muñeca" de una actividad: el detectado en su detalle; sin detalle, `config.sensor` (default banda)."""
    p = (details.get(str(id_de(activity))) or {}).get("pulso")
    return p if p in ("banda", "muñeca") else (config.get("sensor") or "banda")


def zona_de_fc(fc: float, zonas: list) -> str:
    """Zona de una FC con las zonas del dashboard (piso incluido): debajo del piso de Z1 es Z0; del piso de Z5 para arriba, Z5."""
    zona = "Z0"
    for z, piso, _ in zonas:
        if fc >= piso:
            zona = z
    return zona


def minutos_zona_serie(serie: list, zonas: list, max_hueco: int = 10) -> dict:
    """Minutos en Z0..Z5 de una serie [seg, metros, fc] con las zonas del dashboard. Cada muestra pesa lo que falta
    para la siguiente (máx. `max_hueco` s: una pausa no cuenta) y la última pesa lo mismo que la anterior. Sin FC no cuenta."""
    minutos = dict.fromkeys(["Z0", *ZONAS], 0.0)
    for i, (seg, _, fc) in enumerate(serie):
        if fc is None:
            continue
        if i + 1 < len(serie):
            peso = min(serie[i + 1][0] - seg, max_hueco)
        else:
            peso = min(seg - serie[i - 1][0], max_hueco) if i else 0
        minutos[zona_de_fc(fc, zonas)] += max(peso, 0) / 60
    return minutos


MAX_HUECO_MUESTRAS_S = 60   # phone samples come ~every 12 s; a longer gap (a pause) counts nothing


def minutos_zona_muestras(muestras: list, zonas: list, max_hueco: int = MAX_HUECO_MUESTRAS_S) -> dict:
    """Minutos en Z0..Z5 de las muestras de un teléfono [[seg desde el inicio, lpm], ...]. Cada muestra pesa el tiempo hasta la
    siguiente; un hueco de más de `max_hueco` s no cuenta nada. La última muestra no pesa (no se sabe cuánto duró)."""
    minutos = dict.fromkeys(["Z0", *ZONAS], 0.0)
    pts = sorted((m for m in muestras or [] if isinstance(m, (list, tuple)) and len(m) >= 2 and m[1]), key=lambda m: m[0])
    for (seg, fc), (sig, _) in zip(pts, pts[1:]):
        peso = sig - seg
        if 0 < peso <= max_hueco:
            minutos[zona_de_fc(fc, zonas)] += peso / 60
    return minutos


def minutos_muestras_z1_z5(activity: dict, details: dict, zonas: list):
    """Minutos en Z1..Z5 de una actividad con muestras de teléfono; None si no las trae."""
    muestras = (details.get(str(id_de(activity))) or {}).get("fc_muestras")
    if not muestras:
        return None
    zm = minutos_zona_muestras(muestras, zonas)
    return {z: zm[z] for z in ZONAS}


def zona_minutos(activity: dict, details: dict, zonas: list):
    """Minutos en Z0..Z5 de una actividad: de la serie de FC si existe; si no, de las muestras del teléfono; si no, de las zonas del reloj
    (`hrTimeInZone_*`, con Z0 = duración − suma). None si no hay ni uno ni otro. Fuente del esfuerzo, la carga y el plan vs real."""
    serie = (details.get(str(id_de(activity))) or {}).get("serie")
    if serie:
        return minutos_zona_serie(serie, zonas)
    muestras = (details.get(str(id_de(activity))) or {}).get("fc_muestras")
    if muestras:
        return minutos_zona_muestras(muestras, zonas)
    if activity.get("hrTimeInZone_1") is None:
        return None
    zm = zone_minutes(activity)
    return {"Z0": max(0.0, (activity.get("duration") or 0) / 60 - sum(zm.values())), **zm}


def zonas_sin_garmin(config: dict, reposo_telefono, reloj=None, pcts=(50, 60, 70, 80, 90)):
    """Zonas de quien no tiene zonas de Garmin: (zonas, origen) o None si no hay de dónde sacar una FC máxima.
    Máxima: la escrita por la persona > la del reloj de Garmin > Tanaka por edad (o año de nacimiento).
    Reposo: el escrito > el promedio de 7 días del teléfono (`reposo_telefono`). Con máxima y reposo, Karvonen (origen
    «calculadas»); solo con máxima, % de la máxima (origen «edad» si salió de Tanaka, «calculadas» si no)."""
    edad = config.get("edad")
    por_edad = tanaka(edad) if _num(edad) is not None else None
    mx = config.get("fc_max_escrita") or reloj or por_edad
    if not mx:
        return None
    reposo = config.get("fc_reposo_escrita") or reposo_telefono
    if reposo and reposo < mx:
        return zones(mx, round(reposo), list(pcts)), "calculadas"
    return zones(mx, 0, list(pcts)), "edad" if mx == por_edad else "calculadas"


def pedir_nacimiento(config: dict, reloj, zonas_g, zonas_p) -> bool:
    """¿No hay de dónde sacar la FC máxima (sin zonas de Garmin ni propias, sin máxima ni edad)? Entonces el sitio pide el año."""
    return not (zonas_g or zonas_p or reloj or config.get("fc_max_escrita") or _num(config.get("edad")) is not None)


SUGERIR_VENTANA_DIAS = 14   # how far back an activity can suggest a new max
SUGERIR_MARGEN = 3          # bpm above the max in use before the hint shows
SUGERIR_MUESTRAS = 3        # consecutive samples ...
SUGERIR_SEGUNDOS = 30       # ... or seconds at or above the value count as sustained


def _lecturas_fc(detalle: dict) -> list:
    """[(segundos, lpm)] ordenadas de lo que trae el detalle de una actividad: `serie` de Garmin ([seg, metros, fc]) o
    `fc_muestras` del teléfono ([seg, lpm]). Sin FC o con valores raros, lista vacía."""
    crudo = [(m[0], m[2]) for m in detalle.get("serie") or [] if isinstance(m, (list, tuple)) and len(m) >= 3] or \
            [(m[0], m[1]) for m in detalle.get("fc_muestras") or [] if isinstance(m, (list, tuple)) and len(m) >= 2]
    return sorted((s, fc) for s, fc in crudo if _num(s) is not None and _num(fc) is not None and 0 < fc <= FC_MAX_RANGO[1])


def fc_sostenida(lecturas: list) -> int | None:
    """La FC más alta mantenida: el mayor valor v tal que hubo 3 lecturas seguidas (o al menos 30 s de lecturas seguidas) a v o más.
    Un pico suelto no cuenta. None si no hay lecturas suficientes."""
    mejor = None
    n = len(lecturas)
    for i in range(n):
        for j in range(i + 1, n):
            if j - i + 1 >= SUGERIR_MUESTRAS or lecturas[j][0] - lecturas[i][0] >= SUGERIR_SEGUNDOS:
                piso = min(fc for _, fc in lecturas[i:j + 1])
                mejor = piso if mejor is None else max(mejor, piso)
                break
    return round(mejor) if mejor is not None else None


def sugerir_fc_max(config: dict, actividades: list, details: dict, hoy, reloj, zonas_g):
    """FC máxima que Hoy sugiere usar (int) o None. Solo sin Garmin: sin zonas de Garmin ni del reloj, sin método de zonas escrito que
    ya traiga su máxima (reserva, manual) y con una máxima en uso (escrita o por edad). Cuenta una corrida de los últimos 14 días cuya FC
    sostenida supera la máxima en uso por 3 lpm o más; el valor que la persona ya rechazó (`fc_max_rechazada`) no se vuelve a preguntar,
    uno más alto sí."""
    if zonas_g or reloj or config.get("garmin_conectado", True) is not False:
        return None
    if (config.get("zonas_perfil") or {}).get("metodo") in ("reserva", "manual"):
        return None
    edad = config.get("edad")
    en_uso = config.get("fc_max_escrita") or (tanaka(edad) if _num(edad) is not None else None)
    if not en_uso:
        return None
    desde = hoy - timedelta(days=SUGERIR_VENTANA_DIAS)
    mejor = 0
    for a in actividades:
        if desde <= day_of(a) <= hoy:
            v = fc_sostenida(_lecturas_fc(details.get(str(id_de(a))) or {}))
            mejor = max(mejor, v or 0)
    rechazada = config.get("fc_max_rechazada") or 0
    return mejor if mejor >= en_uso + SUGERIR_MARGEN and mejor > rechazada else None


def fc_referencia(zonas: list) -> int:
    """FC de referencia para comparar ritmos: la mitad de Z2."""
    _, piso, techo = zonas[1]
    return round((piso + techo) / 2)


def zonas_de(config: dict) -> list:
    """Zonas del dashboard (las que build deja en config["zonas"]); si no, Karvonen con FC reposo 60 (solo pruebas)."""
    return config.get("zonas") or zones(config["max_hr"], 60, config.get("zone_pcts", [50, 60, 70, 80, 90]))


def max_hr_progress(activities: list, config: dict, details: dict = None) -> dict:
    """Progreso de la medición de FC máx con correa en las sesiones intensas (desde `fc_max_correa_desde`)."""
    desde = config.get("fc_max_correa_desde")
    if not desde:
        return {"sesiones": [], "pico": None, "estimacion": None, "revisar": False, "pulso_pico": None,
                "semanas_medidas": 0, "listo": False, "configurada": False}
    desde = date.fromisoformat(desde)
    intensas = {c["id"] for c in categorias_intensas(config)}
    ses = [a for a in activities if classify(a, config) in intensas
           and day_of(a) >= desde and a.get("maxHR")]
    sesiones = sorted(({"fecha": day_of(a).isoformat(), "max_hr": a["maxHR"]} for a in ses),
                      key=lambda s: s["fecha"])
    # el pico sale de las sesiones con banda; solo si no hay ninguna, de las de muñeca (menos confiables)
    con_banda = [a["maxHR"] for a in ses if pulso_de(a, details or {}, config) == "banda"]
    pico = max(con_banda) if con_banda else max((s["max_hr"] for s in sesiones), default=None)
    pulso_pico = None if pico is None else "banda" if con_banda else "muñeca"
    estimacion = max(pico + 3, config["max_hr_floor"]) if pico is not None else None
    semanas = {day_of(a) - timedelta(days=day_of(a).weekday()) for a in ses}
    return {"sesiones": sesiones, "pico": pico, "estimacion": estimacion,
            "revisar": estimacion is not None and estimacion > config["max_hr_review_above"],
            "pulso_pico": pulso_pico, "semanas_medidas": len(semanas), "listo": len(semanas) >= 2, "configurada": True}


def watch_max_hr(hr_zones):
    """FC máx que usa el reloj (perfil DEFAULT); None si Garmin no la da."""
    perfiles = hr_zones if isinstance(hr_zones, list) else [hr_zones or {}]
    perfil = next((p for p in perfiles if p.get("sport") == "DEFAULT"), perfiles[0] if perfiles else {})
    return perfil.get("maxHeartRateUsed")


def max_hr_above_watch(estimacion, reloj, pulso: str = "banda", pico=None):
    """Aviso de FC máx: sin valor de Garmin, cómo sacarla (más el consejo de la banda); con valor y estimación mayor,
    que la cambie en Garmin (seguro si el pico salió de banda, con cautela si fue de muñeca); si no, None."""
    if reloj is None:
        return tt("motor.aviso.fcmax_sin") + " " + tt("motor.aviso.banda_consejo")
    if estimacion is None or estimacion <= reloj:
        return None
    if pulso == "muñeca":
        return tt("motor.aviso.fcmax_muneca", pico=round(pico if pico is not None else estimacion - 3))
    return tt("motor.aviso.fcmax", est=round(estimacion))
