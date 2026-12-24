"""Lee config.yaml (personal) + defaults.yaml (motor) y devuelve el dict plano que usa el código.

USER_DIR: variable de entorno GARMIN_USER_DIR si existe; si no, la raíz del repo.
De ahí salen config.yaml y plan/, y ahí se escribe data/.
"""
import os
import re
from datetime import date
from pathlib import Path

import yaml

from dashboard import unidades
from dashboard.fechas import ZONA_DEFAULT
from dashboard.metricas.zonas import FC_MAX_RANGO, FC_REPOSO_RANGO, fc_max_de_perfil, normalizar_zonas, tanaka

ROOT = Path(__file__).parent.parent
USER_DIR = Path(os.environ.get("GARMIN_USER_DIR") or ROOT)
DIAS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
_DIA_IDX = {"lun": 0, "mar": 1, "mie": 2, "mié": 2, "jue": 3, "vie": 4, "sab": 5, "sáb": 5, "dom": 6}
NIVELES = ("novato", "intermedio", "corredor")
INTENSIDADES = ("solo_z2", "z2_poca_z3", "calidad")
CALIDAD_TIPOS = ("tempo_z3", "threshold", "intervalos", "progresivo", "fartlek")
MAX_CATEGORIAS = 4
# Íconos de site/iconos.js. Cada tipo de Garmin se mapea a uno; Python decide, el sitio solo pinta.
ICONOS = ("correr", "medalla", "mancuerna", "rayo", "bici", "nadar", "caminar", "yoga", "punto")
ICONO_TIPO = {
    "running": "correr", "treadmill_running": "correr", "trail_running": "correr", "track_running": "correr",
    "strength_training": "mancuerna", "hiit": "rayo", "cardio": "rayo",
    "cycling": "bici", "indoor_cycling": "bici", "virtual_ride": "bici", "spinning": "bici",
    "road_biking": "bici", "mountain_biking": "bici",
    "lap_swimming": "nadar", "open_water_swimming": "nadar", "walking": "caminar", "hiking": "caminar",
    "yoga": "yoga", "pilates": "yoga",
}


def icono_de_tipo(type_key) -> str:
    """Ícono de un typeKey de Garmin; "punto" si no tiene uno propio."""
    return ICONO_TIPO.get(type_key, "punto")
# Color de cada categoría según cuántas hay (validado con el skill dataviz, claro y oscuro: el naranja
# es de la corrida y nunca queda junto al amarillo ni al magenta en la pila de la carga semanal).
CLASES = {1: ["azul"], 2: ["azul", "aqua"], 3: ["azul", "aqua", "violeta"],
          4: ["azul", "amarillo", "violeta", "aqua"]}


class ConfigError(ValueError):
    """Error de configuración con mensaje en español."""


def _leer_yaml(path: Path) -> dict:
    try:
        datos = yaml.safe_load(path.read_text())
    except yaml.YAMLError as e:
        raise ConfigError(f"{path.name} no es un YAML válido: {e}") from e
    return datos or {}


def _fecha(valor, campo: str) -> str:
    if isinstance(valor, date):
        return valor.isoformat()
    try:
        return date.fromisoformat(str(valor)).isoformat()
    except ValueError as e:
        raise ConfigError(f"{campo}: '{valor}' no es una fecha AAAA-MM-DD") from e


def _dia(valor, campo: str) -> int:
    clave = str(valor).strip().lower()
    if clave not in _DIA_IDX:
        raise ConfigError(f"{campo}: '{valor}' no es un día (lun, mar, mié, jue, vie, sáb, dom)")
    return _DIA_IDX[clave]


def _requerido(d: dict, clave: str, donde: str):
    if d.get(clave) in (None, ""):
        raise ConfigError(f"Falta `{clave}` en la sección `{donde}` de config.yaml")
    return d[clave]


SIEMPRE = ("caminar", "otra")   # categorías que toda config trae (las caminatas y lo registrado a mano caen ahí)


def _categorias(brutas: list, maximo: int | None = MAX_CATEGORIAS) -> list:
    if not brutas:
        raise ConfigError("`actividades.categorias` está vacía; quita la sección para usar las de por defecto")
    if maximo and len(brutas) > maximo:
        raise ConfigError(f"Máximo {MAX_CATEGORIAS} categorías de actividad (hay {len(brutas)})")
    out, ids = [], set()
    for i, c in enumerate(brutas):
        for k in ("id", "nombre", "letra", "tipos"):
            if not c.get(k):
                raise ConfigError(f"La categoría {i + 1} no tiene `{k}`")
        if c["id"] in ids or c["id"] == "run":
            raise ConfigError(f"El id de categoría '{c['id']}' está repetido o reservado")
        ids.add(c["id"])
        icono = c.get("icono") or icono_de_tipo(c["tipos"][0])
        if icono not in ICONOS:
            raise ConfigError(f"La categoría '{c['id']}' tiene icono '{icono}'; usa: {', '.join(ICONOS)}")
        out.append({"id": c["id"], "nombre": c["nombre"], "letra": c["letra"], "tipos": list(c["tipos"]),
                    "intensa": bool(c.get("intensa", False)), "clase": CLASES[min(len(brutas), 4)][i % 4], "icono": icono})
    return out


def _categorias_efectivas(propias: list, defecto: list) -> list:
    """Todas las categorías por defecto + las propias que traigan configs viejas (ya no se elige: nada se filtra).
    Las propias van primero (ganan al clasificar); una por defecto que ya cubren por completo se omite."""
    propias = _categorias(propias) if propias else []
    base = _categorias(defecto, None)
    tomados = {t for c in propias for t in c["tipos"]}
    ids = {c["id"] for c in propias}
    return propias + [c for c in base if c["id"] not in ids and (c["id"] in SIEMPRE or not set(c["tipos"]) <= tomados)]


PRUEBAS_TIPOS = ("fc_fija", "trote_continuo", "5k")
ESCALERA = ["3/1", "5/1", "8/1", "12/1", "continuo"]   # trote/caminata (minutos de trote por 1' de caminata) hasta correr continuo
SENSORES = ("banda", "muñeca")
EVENTOS_TIPOS = ("viaje", "enfermedad", "lesion")
MODOS_VIAJE = ("pausa", "menos", "igual")   # viaje: no corro / corro menos (2 Z2 cortas) / sigo igual (solo se ve en el calendario)


def _metas(brutas: list) -> list:
    """Metas con fecha [{id, tipo: "carrera", fecha, distancia_km, nombre}], por fecha. Sin metas = base aeróbica (lo de hoy)."""
    out = []
    for i, x in enumerate(brutas):
        if (x.get("tipo") or "carrera") != "carrera":
            raise ConfigError(f"corrida.metas: la meta {i + 1} debe ser de tipo `carrera`")
        km = x.get("distancia_km")
        try:
            km = float(km) if km not in (None, "") else None
        except (TypeError, ValueError):
            raise ConfigError(f"corrida.metas: la distancia de la meta {i + 1} no es un número") from None
        if km is not None and not 0 < km <= 400:
            raise ConfigError(f"corrida.metas: la distancia de la meta {i + 1} debe estar entre 0 y 400 km")
        out.append({"id": str(x.get("id") or f"m{i + 1}"), "tipo": "carrera", "fecha": _fecha(_requerido(x, "fecha", "corrida.metas"), "corrida.metas"),
                    "distancia_km": km, "nombre": str(x.get("nombre") or "Carrera")[:60],
                    "en_plan": bool(x.get("en_plan", False)),   # en_plan (metas viejas): la semana de carrera ya está construida dentro de un plan v6
                    "de_paso": bool(x.get("de_paso", False))})   # de_paso: la carrera reemplaza la larga de su semana; el plan no cambia
    return sorted(out, key=lambda x: x["fecha"])


def _carreras(brutas: list, metas: list) -> list:
    """Carreras agregadas [{fecha, distancia_km}] de `corrida.carreras` (una fecha suelta, o `{fecha, distancia_km}`) y de las metas,
    sin repetir. Sin distancia (o con una que no sirve) = cualquier corrida de ese día cuenta, la más larga."""
    out = []
    for x in brutas:
        fecha, km = (x.get("fecha"), x.get("distancia_km")) if isinstance(x, dict) else (x, None)
        try:
            km = float(km) if km not in (None, "") else None
        except (TypeError, ValueError):
            km = None
        out.append({"fecha": _fecha(fecha, "corrida.carreras"), "distancia_km": km if km and 0 < km <= 400 else None})
    out += [{"fecha": m["fecha"], "distancia_km": m["distancia_km"]} for m in metas]
    return sorted({(x["fecha"], x["distancia_km"]): x for x in out}.values(), key=lambda x: (x["fecha"], x["distancia_km"] or 0))


def _marcas_carrera(brutas) -> dict:
    """`corrida.marcas_carrera` {"AAAA-MM-DDTHH:MM": true|false}: lo marcado a mano gana a todo. Lo que no tenga esa forma se ignora."""
    if not isinstance(brutas, dict):
        return {}
    return {str(k): v for k, v in brutas.items() if isinstance(v, bool) and re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d", str(k))}


def _eventos(brutos: list) -> list:
    """Eventos [{id, tipo, desde, hasta, correr}]: viaje (con fechas; `correr` dice si podrás correr) y enfermedad o
    lesión (`hasta` vacío = sigue vigente)."""
    out = []
    for i, x in enumerate(brutos):
        tipo = x.get("tipo")
        if tipo not in EVENTOS_TIPOS:
            raise ConfigError(f"corrida.eventos: tipo '{tipo}' no válido; usa: {', '.join(EVENTOS_TIPOS)}")
        desde = _fecha(_requerido(x, "desde", "corrida.eventos"), "corrida.eventos")
        hasta = _fecha(x["hasta"], "corrida.eventos") if x.get("hasta") else None
        if tipo == "viaje" and hasta is None:
            raise ConfigError("corrida.eventos: un viaje necesita fecha de regreso")
        if hasta and hasta < desde:
            raise ConfigError("corrida.eventos: la fecha final es anterior a la inicial")
        modo = x.get("modo") if x.get("modo") in MODOS_VIAJE else ("menos" if x.get("correr") else "pausa")
        if tipo != "viaje":
            modo = "pausa"
        out.append({"id": str(x.get("id") or f"e{i + 1}"), "tipo": tipo, "desde": desde, "hasta": hasta,
                    "modo": modo, "correr": modo == "menos"})   # `correr` = «menos» (config vieja)
    return sorted(out, key=lambda x: (x["desde"], x["id"]))


def _pruebas(brutas: list) -> list:
    """Resultados de pruebas anteriores [{fecha, tipo, valor}], por fecha. `valor` es lo que publica el sitio:
    ritmo (s/km) a FC fija, % de trote continuo o segundos de los 5 km."""
    out = []
    for i, p in enumerate(brutas):
        for k in ("fecha", "tipo", "valor"):
            if p.get(k) in (None, ""):
                raise ConfigError(f"La prueba {i + 1} de `corrida.pruebas` no tiene `{k}`")
        if p["tipo"] not in PRUEBAS_TIPOS:
            raise ConfigError(f"corrida.pruebas: tipo '{p['tipo']}' no válido; usa: {', '.join(PRUEBAS_TIPOS)}")
        out.append({"fecha": _fecha(p["fecha"], "corrida.pruebas"), "tipo": p["tipo"], "valor": float(p["valor"])})
    return sorted(out, key=lambda x: x["fecha"])


def leer_config_yaml(ruta) -> dict:
    """config.yaml crudo (sin validar ni completar). `ruta` puede ser el archivo o su carpeta.
    Es el mismo formato que la web guarda en la tabla `ajustes`."""
    ruta = Path(ruta) if ruta else USER_DIR
    ruta = ruta if ruta.is_file() else ruta / "config.yaml"   # acepta el archivo o su carpeta
    if not ruta.exists():
        raise ConfigError(f"No existe {ruta}. Corre /setup en Claude Code para crearlo "
                          "(o copia config.example.yaml como config.yaml).")
    return _leer_yaml(ruta)


def _saltos(brutos) -> list:
    """`corrida.saltos`: [{lunes, semana, quita}] (por defecto []). Los mal formados se ignoran sin romper nada."""
    out = []
    for s in brutos if isinstance(brutos, list) else []:
        try:
            lunes = date.fromisoformat(str(s["lunes"]))
            semana, quita = int(s["semana"]), sorted({int(q) for q in s.get("quita") or []})
        except (KeyError, TypeError, ValueError, AttributeError):
            continue
        if lunes.weekday() == 0 and semana >= 1:
            out.append({"lunes": lunes.isoformat(), "semana": semana, "quita": quita})
    return out


FC_MAX_FABRICA = 190   # la FC máxima que el motor inventa cuando la persona no tiene ajustes


def _entero_en(v, lo, hi):
    """Entero (no bool) entre lo y hi, o None."""
    return int(v) if isinstance(v, (int, float)) and not isinstance(v, bool) and lo <= v <= hi else None


def normalizar_config(crudo: dict) -> dict:
    """Config plana lista para build/metrics/garmin_connect a partir del dict crudo. Truena con ConfigError.
    La clave `modo` de configs viejas ("pages" o "web") se ignora: la web es el único modo."""
    defaults = _leer_yaml(Path(__file__).parent / "defaults.yaml")
    cfg = crudo or {}
    perfil, corrida = cfg.get("perfil") or {}, cfg.get("corrida") or {}
    act = cfg.get("actividades") or {}

    tz = _requerido(perfil, "zona_horaria", "perfil")
    edad, fc_max = perfil.get("edad"), perfil.get("fc_max")
    # Año de nacimiento (opcional; ausente o raro = desconocido): manda sobre `edad` y nunca sale en un data.json.
    anio = _entero_en(perfil.get("anio_nacimiento"), 1900, date.today().year)
    if anio is not None:
        edad = date.today().year - anio
    if fc_max is None and edad is None:
        raise ConfigError("Falta `fc_max` o `edad` en la sección `perfil` de config.yaml")
    max_hr = fc_max if fc_max is not None else tanaka(edad)
    # Lo que la persona escribió (opcional): la máxima (190 es la de fábrica del motor, no suya) y el reposo.
    fc_max_escrita = _entero_en(fc_max, *FC_MAX_RANGO)
    fc_max_escrita = None if fc_max_escrita == FC_MAX_FABRICA else fc_max_escrita
    fc_reposo_escrita = _entero_en(perfil.get("fc_reposo"), *FC_REPOSO_RANGO)
    fc_max_rechazada = _entero_en(perfil.get("fc_max_rechazada"), *FC_MAX_RANGO)   # a suggested max the person said «No» to
    # Zonas elegidas por la persona (sin Garmin): la FC máxima del resto del motor sigue al método elegido.
    zonas_perfil = normalizar_zonas(perfil.get("zonas"), edad)
    if zonas_perfil and fc_max_de_perfil(zonas_perfil, edad) is not None:
        max_hr = fc_max_de_perfil(zonas_perfil, edad)
    inicio = _fecha(_requerido(corrida, "inicio", "corrida"), "corrida.inicio")
    if date.fromisoformat(inicio).weekday() != 0:
        raise ConfigError(f"corrida.inicio ({inicio}) debe ser lunes")

    # Claves del motor anterior (nivel, intensidad, calidad, variada, escalón): el plan v6 ya no las lee y solo dan textos de ayuda.
    # Un valor viejo o raro se ignora (cae al de por defecto), nunca es un error.
    nivel = corrida.get("nivel") if corrida.get("nivel") in NIVELES else "intermedio"
    intensidad = corrida.get("intensidad") if corrida.get("intensidad") in INTENSIDADES else "z2_poca_z3"
    tipos_cal = [t for t in corrida.get("calidad_tipos") or [] if t in CALIDAD_TIPOS]
    variada = bool(corrida.get("variada", False))
    base = {"z2": 20, "larga": 40, **(corrida.get("base_min") or {})}
    pruebas = _pruebas(corrida.get("pruebas") or [])

    categorias = _categorias_efectivas(act.get("categorias") or [], defaults["categorias"])
    # `actividades.semana` (v4.1 y antes) se tolera y se ignora: ya no se asume ninguna semana típica.
    pierna = sorted(_dia(d, "actividades.dias_pierna") for d in act.get("dias_pierna") or [])

    sensor = perfil.get("sensor") or "banda"
    if sensor not in SENSORES:
        raise ConfigError(f"perfil.sensor '{sensor}' no válido; usa: {', '.join(SENSORES)}")
    escalon = corrida.get("escalon") if corrida.get("escalon") in ESCALERA else None
    metas = _metas(corrida.get("metas") or [])
    carreras = _carreras(corrida.get("carreras") or [], metas)
    eventos = _eventos(corrida.get("eventos") or [])
    caminatas = bool(corrida.get("caminatas", False)) if escalon is None else escalon != "continuo"

    umbrales = {**defaults["umbrales"], **(cfg.get("umbrales") or {})}
    tol = umbrales.get("tolerancia_facil_min")
    if isinstance(tol, bool) or not isinstance(tol, (int, float)) or tol < 0:   # valor raro -> el default
        umbrales["tolerancia_facil_min"] = defaults["umbrales"]["tolerancia_facil_min"]
    for clave in ("larga_sobre_facil", "plan_carga_alta"):   # multiplicadores nuevos: un valor raro cae al default
        v = umbrales.get(clave)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or v < 1:
            umbrales[clave] = defaults["umbrales"][clave]
    desde = perfil.get("fc_max_correa_desde")
    return {
        "sin_plan": bool(cfg.get("sin_plan", defaults.get("sin_plan", False))),   # sin plan: el sitio muestra «tu semana»
        "unidades": unidades.normalize(cfg.get("unidades", defaults.get("unidades"))),   # km | mi; un valor raro cae a km
        "idioma": _idioma(cfg.get("idioma")),   # es | en; None = el del navegador (el sitio lo decide)
        "menu": list(cfg.get("menu") or []),   # solo la web: [{texto, url}] para ui.menu
        "acciones_url": cfg.get("acciones_url"),
        "plan_acciones": [{"texto": str(i["texto"]), "url": str(i["url"])} for i in cfg.get("plan_acciones") or []],   # solo la web
        "zonas_url": cfg.get("zonas_url") or None,
        "fc_max_url": cfg.get("fc_max_url") or None,   # solo la web: POST de la sugerencia de FC máxima (`ui.sugerir_fc_max`)   # solo la web: página «Mis zonas» (sin ella, sin botón)
        "fc_inicio_url": cfg.get("fc_inicio_url") or None,   # solo la web: página de la pregunta del pulso (`avisos.pedir_pulso`)
        "aprende_url": cfg.get("aprende_url") or None,   # solo la web: raíz de Aprende para las ligas «¿Por qué?» (sin ella, sin ligas)
        "plan_url": cfg.get("plan_url") or None,   # solo la web: página del plan, botón «Ajustar mi plan» (sin ella, sin botón)
        "cuerpo_nuevo": cfg.get("cuerpo_nuevo") or None,   # solo la web: liga de «Agregar medición» (sin ella, sin botón)
        "editar_urls": dict(cfg.get("editar_urls") or {}),   # solo la web: {"<n>/<id>": url}
        **umbrales,
        "titulo": perfil.get("titulo") or "Mi entreno",
        "timezone": tz, "edad": edad, "anio_nacimiento": anio,
        "fc_max_escrita": fc_max_escrita, "fc_reposo_escrita": fc_reposo_escrita, "fc_max_rechazada": fc_max_rechazada,
        "max_hr": max_hr, "max_hr_floor": perfil.get("fc_max_piso", max_hr), "zonas_perfil": zonas_perfil,
        "fc_max_correa_desde": _fecha(desde, "perfil.fc_max_correa_desde") if desde else None,
        "carreras": sorted({c["fecha"] for c in carreras}),   # solo fechas: lo lee el tubo (`es_carrera`)
        "carreras_def": carreras, "marcas_carrera": _marcas_carrera(corrida.get("marcas_carrera")),
        "sensor": sensor, "escalon": escalon, "escalera": list(ESCALERA), "metas": metas, "eventos": eventos,
        "pausas": sorted({_fecha(p, "pausas") for p in cfg.get("pausas") or []}),   # solo la web (salen de `eventos` y de hoy)
        "pausas_ancladas": bool(cfg.get("pausas_ancladas")),   # solo la web: plan hacia una carrera con fecha (ver `con_pausas`)
        "plan_start": inicio, "semanas_repetidas": list(corrida.get("semanas_repetidas") or []),
        "saltos": _saltos(corrida.get("saltos")),
        "nivel": nivel, "intensidad": intensidad, "calidad_tipos": tipos_cal,
        "caminatas": caminatas, "variada": variada,
        "plan_semanas": int(corrida.get("semanas", 12)), "base_min": base, "pruebas": pruebas,
        "categorias": categorias, "dias_pierna": pierna,
        "tipos_con_detalle": umbrales["run_types"] + [t for c in categorias if c["id"] not in SIEMPRE for t in c["tipos"]],
    }


def crudo_desde_respuestas(inicio: str, edad=None, fc_max=None, zona=ZONA_DEFAULT, pierna=(), titulo="Mi entreno") -> dict:
    """`config.yaml` crudo de una persona nueva (lo usa el asistente del plan, `web/plan_nuevo.py`): perfil, inicio, 12 semanas de
    arranque (el plan v6 las reemplaza al guardar) y días de pierna."""
    perfil = {"titulo": (str(titulo).strip() or "Mi entreno")[:60], "zona_horaria": zona}
    if edad:
        perfil["edad"] = edad
    if fc_max:
        perfil["fc_max"] = fc_max
    return {"perfil": perfil, "corrida": {"inicio": str(inicio), "semanas": 12}, "actividades": {"dias_pierna": list(pierna)}}


def _idioma(v) -> str | None:
    from dashboard import i18n
    v = str(v or "").strip().lower()[:2]
    return v if v in i18n.idiomas() else None


def cargar_config(user_dir=None) -> dict:
    """Config plana lista para build/metrics/garmin_connect. Truena con ConfigError si falta algo."""
    return normalizar_config(leer_config_yaml(user_dir))


def config_por_defecto() -> dict:
    """Config con solo valores por defecto, para quien no tiene config.yaml (repos nuevos que solo son tubo de datos:
    garmin_connect.py solo necesita los tipos de actividad)."""
    return normalizar_config({"perfil": {"zona_horaria": ZONA_DEFAULT, "fc_max": 190},
                              "corrida": {"inicio": "2026-01-05"}})


def categorias_por_defecto() -> list:
    """Las categorías de actividad de defaults.yaml (sin validar): [{id, nombre, letra, tipos, intensa}]."""
    return list(_leer_yaml(Path(__file__).parent / "defaults.yaml")["categorias"])
