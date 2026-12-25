"""Revisa site/data.json antes de publicar: existe, es JSON, trae las claves esperadas y ninguna prohibida.

Uso: python dashboard/validar.py [ruta/data.json]   (sale con código 1 y explica qué falló)
No corre pytest: eso es del repo de Pedro.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
# Claves de primer nivel que puede tener data.json (lista blanca).
CLAVES = {"generado", "datos_al", "zonas", "rhr_promedio_7d", "aviso_zonas", "hoy", "ultima_corrida", "semana",
          "semanas_hoy", "semana_hoy_idx", "semana_libre", "semanas_libres", "racha", "plan", "progreso", "composicion", "detalles", "ui",
          "carreras", "mejores_marcas", "tipos", "ayuda", "idioma", "celebraciones", "cuenta_regresiva",
          "actividades_recientes", "avisos", "sleep_card"}   # avisos: solo la web, [{id, texto, fecha, url relativa}]
# Los de site/iconos.js: los del sistema de diseño (diseno/iconos) más los de siempre por si falta la carpeta.
ICONOS = {"correr", "medalla", "mancuerna", "rayo", "bici", "nadar", "caminar", "yoga", "punto"} | {
    f.stem for f in (ROOT / "diseno" / "iconos").glob("*.svg")}
OBLIGATORIAS = {"generado", "zonas", "hoy", "plan", "progreso", "detalles", "ui", "semanas_hoy"}
# Nada de esto puede aparecer como clave en ningún nivel: IDs de Garmin, nombres, GPS, tramos crudos.
PROHIBIDAS = {"activityId", "activityName", "ownerDisplayName", "ownerFullName", "userProfilePk", "userProfilePK",
              "userProfileId", "uuid", "activityUUID", "displayName", "locationName", "profileImageUrl",
              "ownerProfileImageUrlSmall", "fullName", "emailAddress", "birthDate", "dateOfBirth",
              "ritmo_facil", "ritmo_min_km",   # el ritmo real nunca se publica: solo el km estimado (plan_km, km_est)
              "startLatitude", "startLongitude", "endLatitude", "endLongitude", "splitSummaries", "splits", "serie",
              "fc_muestras"}   # `serie` = FC por segundo y `fc_muestras` = FC del teléfono: nunca se publican


# Ligas que el banner `ui.repo_estado` puede traer (a GitHub y a la página de la key de Garmin); ninguna otra URL.
PREFIJOS_LIGAS = ("https://github.com/", "https://connect.garmin.com/app/settings/")


def _falta_vale(falta) -> bool:
    """El siguiente lugar de la ruta: su nombre, los km que faltan y (opcional) el id de su dibujo; nunca el id del lugar."""
    return (isinstance(falta, dict) and {"lugar", "km"} <= set(falta) <= {"lugar", "km", "dibujo", "repite"}
            and falta.get("repite", True) is True and re.fullmatch(r"[a-z_]{0,20}", str(falta.get("dibujo", ""))) is not None)


def _lugares_valen(lugares) -> bool:
    """Los lugares de una tarjeta de Tu viaje en Hoy (`tipo`: lo que gana, solo en un viaje en orden)."""
    return isinstance(lugares, list) and all(isinstance(x, dict) and {"nombre", "km", "dibujo"} <= set(x) <= {"nombre", "km", "dibujo", "dato", "nota", "tipo"}
                                                    and all(isinstance(x[k], str) for k in ("dato", "nota") if k in x)
                                                    and x.get("tipo", "paso") in ("salida", "paso", "sello", "fin") for x in lugares)


def _orden_vale(x, viaje: dict) -> bool:
    """`orden` + `base` of a Tu viaje card of an ordered trip (B3): the piece number, how many pieces, the goal place and its km, and the stage
    number: only numbers and the name of a place; `base` = km of the earlier pieces."""
    meta = x.get("meta") if isinstance(x, dict) else None
    numero = lambda n, tope: type(n) is int and 1 <= n <= tope   # noqa: E731
    esfuerzo = x.get("repite") if isinstance(x, dict) else None   # the stage being repeated: its name and km only
    repite_vale = esfuerzo is None or (isinstance(esfuerzo, dict) and set(esfuerzo) == {"id", "nombre", "km_hechos", "km"}
                                       and isinstance(esfuerzo["nombre"], str) and len(esfuerzo["nombre"]) <= 80
                                       and all(isinstance(esfuerzo[k], (int, float)) and not isinstance(esfuerzo[k], bool) for k in ("km_hechos", "km")))
    return (isinstance(x, dict) and set(x) - {"repite"} == {"pieza", "piezas", "meta", "etapa"} and repite_vale
            and numero(x["piezas"], 99) and numero(x["pieza"], x["piezas"])
            and isinstance(meta, dict) and set(meta) == {"nombre", "km"} and isinstance(meta["nombre"], str) and len(meta["nombre"]) <= 80
            and not isinstance(meta["km"], bool) and isinstance(meta["km"], (int, float)) and meta["km"] == viaje.get("total")
            and isinstance(x["etapa"], dict) and set(x["etapa"]) == {"n", "de"} and numero(x["etapa"]["de"], 99) and numero(x["etapa"]["n"], x["etapa"]["de"])
            and not isinstance(viaje.get("base"), bool) and isinstance(viaje.get("base"), (int, float)) and viaje["base"] >= 0)


def _paso_vale(paso) -> bool:
    """El globito de «cosa nueva» en Hoy: el id de la cosa, su nombre, la frase y el nombre del lugar (opcional; `nuevo`: True si la persona cruzó ese lugar en los últimos 7 días; nunca el id del lugar ni fechas)."""
    return (isinstance(paso, dict) and set(paso) - {"lugar", "nuevo", "cuando"} == {"cosa", "nombre", "dato"} and re.fullmatch(r"[a-z_]{3,16}", str(paso["cosa"])) is not None
            and isinstance(paso["nombre"], str) and isinstance(paso["dato"], str)
            and ("lugar" not in paso or isinstance(paso["lugar"], str)) and ("nuevo" not in paso or paso["nuevo"] is True)
            and ("cuando" not in paso or (isinstance(paso["cuando"], str) and len(paso["cuando"]) <= 30)))


def _premio_vale(paso) -> bool:
    """The «new prize» globito that takes the place of `paso` (dances B7): {cosa «premio_<zone>_<clave>», titulo, dato, zona}."""
    return (isinstance(paso, dict) and set(paso) - {"cuando"} == {"cosa", "titulo", "dato", "zona"}
            and ("cuando" not in paso or (isinstance(paso["cuando"], str) and len(paso["cuando"]) <= 30))
            and re.fullmatch(r"premio_(yucatan|holanda|camino_primitivo|baja_california)_(baile[123]|mascota|oro|paliacate|botas|cinturon|chaleco|sombrero)", str(paso["cosa"])) is not None
            and paso["zona"] in ("yucatan", "holanda", "camino_primitivo", "baja_california") and isinstance(paso["titulo"], str) and isinstance(paso["dato"], str))


def _resumen_vale(x) -> bool:
    """The one summary item of a long absence: {cosa «resumen_nuevas», nombre, dato, zona, lista (≤ 60 short texts), cosas (their ids)}."""
    return (isinstance(x, dict) and set(x) == {"cosa", "nombre", "dato", "zona", "lista", "cosas"} and x["cosa"] == "resumen_nuevas"
            and all(isinstance(x[k], str) for k in ("nombre", "dato")) and _zona_vale(x["zona"])
            and isinstance(x["lista"], list) and len(x["lista"]) <= 60 and all(isinstance(t, str) and len(t) <= 120 for t in x["lista"])
            and isinstance(x["cosas"], list) and len(x["cosas"]) <= 60 and all(isinstance(t, str) and len(t) <= 60 for t in x["cosas"]))


def _novedad_vale(x) -> bool:
    """One item of `ui.novedades`: a prize, a garment or the long-absence summary."""
    return _premio_vale(x) or _resumen_vale(x) or (isinstance(x, dict) and _zona_vale(x.get("zona")) and _paso_vale({k: v for k, v in x.items() if k != "zona"}))


def _zona_vale(zona) -> bool:
    """El id de la zona (país) del viaje: la usan «Mi monito» y sus entradas. Nunca un id de lugar."""
    return isinstance(zona, str) and re.fullmatch(r"[a-z_]{3,20}", zona) is not None


def _viste_vale(viste) -> bool:
    """Lo que lleva puesto el monito: ids de cosa, sin repetir (nunca ids de lugar)."""
    return (isinstance(viste, list) and 0 < len(viste) <= 30 and len(set(map(str, viste))) == len(viste)
            and all(re.fullmatch(r"[a-z_]{3,16}", str(x)) for x in viste))


def _mascota_vale(mascota) -> bool:
    """The pet a person chose in the zone of the trip (an id like «vaca»; never anything else)."""
    return isinstance(mascota, str) and re.fullmatch(r"[a-z_]{3,16}", mascota) is not None


def _foto_vale(foto) -> bool:
    return foto is None or bool(re.fullmatch(r"/perfil/foto/\d+", str(foto)))


def _km_antes_vale(antes, km) -> bool:
    """`km_antes` de una tarjeta de Tu viaje: un número entre 0 y los km de la tarjeta."""
    return not isinstance(antes, bool) and isinstance(antes, (int, float)) and 0 <= antes <= km


def _llegada_vale(x, estado: str) -> bool:
    """`llegada` of a Tu viaje card (docs/PLAN_LLEGADA.md): {id, ruta, ruta_id, sentido, veces, sello, href_pasaporte, premios}; no dates, no place ids."""
    base = {"id", "ruta", "ruta_id", "sentido", "veces", "sello", "href_pasaporte", "premios"}
    # an ordered trip (Baja California, B4) adds the scene of the place it reaches (`llegada-<place>`, a drawing id; never a date or a person)
    if not isinstance(x, dict) or set(x) - {"escena", "meta", "href_viaje", "fin"} != base or estado == "invitar":
        return False
    if ("meta" in x) != ("href_viaje" in x) or ("meta" in x and (x["meta"] is not True or "escena" not in x
                                                                  or re.fullmatch(r"#viaje/mio|#juntos/\d+/viaje", str(x["href_viaje"])) is None)):
        return False   # a goal arrival leads to the trip page (the two choices live there)
    if "fin" in x and (x["fin"] is not True or "meta" not in x):
        return False   # `fin`: that goal is the last one of the trip (only a goal can be it)
    if "escena" in x and re.fullmatch(r"llegada-[a-z0-9_]+", str(x["escena"])) is None:
        return False
    sello = x["sello"]
    return (re.fullmatch(r"(p|g\d+)-[a-z0-9_]+-(ida|regreso)-\d+", str(x["id"])) is not None and isinstance(x["ruta"], str)
            and re.fullmatch(r"[a-z0-9_]+", str(x["ruta_id"])) is not None and x["sentido"] in ("ida", "regreso") and type(x["veces"]) is int and x["veces"] >= 1
            and isinstance(sello, dict) and sello.get("fecha") == "" and sello.get("detalle") == ""
            and re.fullmatch(r"#viaje/mio/pasaporte", str(x["href_pasaporte"])) is not None and isinstance(x["premios"], list) and len(x["premios"]) <= 6
            and all(isinstance(q, dict) and set(q) == {"clave", "titulo", "href"} and re.fullmatch(r"(baile[123]|mascota|oro|paliacate|botas|cinturon|chaleco|sombrero|abre_[a-z0-9_]+)", str(q["clave"])) is not None
                    and isinstance(q["titulo"], str) and re.fullmatch(r"#(monito/[a-z_]{3,20}|viaje/mio|juntos/\d+/viaje)", str(q["href"])) is not None for q in x["premios"]))


def _version_vale(x: dict) -> bool:
    """`version` of a Tu viaje card in Hoy: only a walking route has it («<ruta> · versión caminata», a short text)."""
    return "version" not in x or (isinstance(x["version"], str) and 0 < len(x["version"]) <= 120 and str(x.get("ruta_id", "")).endswith("__caminata"))


def _trae_vale(x) -> bool:
    """`trae` of a trip card: {km, guardados}, two km numbers (leftovers applied and leftovers kept saved)."""
    return (isinstance(x, dict) and set(x) == {"km", "guardados"}
            and all(not isinstance(x[k], bool) and isinstance(x[k], (int, float)) and 0 <= x[k] <= 100000 for k in x))


def _viaje_grupo_vale(x) -> bool:
    """Una tarjeta de `ui.viajes_grupo`: dos formas exactas, sin fechas."""
    tarjeta = {"estado", "grupo_id", "grupo", "ruta_id", "ruta", "sentido", "km", "total", "lugares", "corredores"}
    formas = {"en_camino": tarjeta | {"pct", "falta"}, "llego": tarjeta}
    if not isinstance(x, dict) or set(x) - {"paso", "zona", "km_antes", "llegada", "version", "mi_km", "mi_incluye", "mi_tarde", "mi_tope", "mi_desde", "trae", "auto", "cambio", "cambiar_semana", "es_admin", "admin_nombre", "orden", "base"} != formas.get(str(x.get("estado")), None):
        return False
    if "mi_km" in x and (isinstance(x["mi_km"], bool) or not isinstance(x["mi_km"], (int, float)) or not 0 <= x["mi_km"] <= x["km"] + 0.1):
        return False
    if "paso" in x and (x["estado"] != "en_camino" or not (_paso_vale(x["paso"]) or _premio_vale(x["paso"]))):
        return False
    if "mi_incluye" in x and (isinstance(x["mi_incluye"], bool) or not isinstance(x["mi_incluye"], (int, float)) or not 0 < x["mi_incluye"] <= x["km"] + 0.1):
        return False
    if ("trae" in x and not (x["estado"] == "en_camino" and _trae_vale(x["trae"]))) or ("auto" in x and x["auto"] is not True) or ("cambio" in x and x["cambio"] is not True) or ("mi_tarde" in x and x["mi_tarde"] is not True):
        return False
    if any(k in x and x[k] is not True for k in ("cambiar_semana", "es_admin")) or ("admin_nombre" in x and not (isinstance(x["admin_nombre"], str) and len(x["admin_nombre"]) <= 80)):
        return False
    if "mi_desde" in x and not (isinstance(x["mi_desde"], str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", x["mi_desde"])):
        return False
    if "llegada" in x and not _llegada_vale(x["llegada"], x["estado"]):
        return False
    if (("orden" in x) != ("base" in x)) or ("orden" in x and not _orden_vale(x["orden"], x)):
        return False
    corredores = x["corredores"]
    if "km_antes" in x and (x["estado"] != "en_camino" or isinstance(x["km_antes"], bool) or not isinstance(x["km_antes"], (int, float)) or not 0 <= x["km_antes"] <= x["km"]):
        return False
    return (type(x["grupo_id"]) is int and _version_vale(x) and ("zona" not in x or _zona_vale(x["zona"])) and x["sentido"] in ("ida", "regreso") and _lugares_valen(x["lugares"])
            and ("falta" not in x or (isinstance(x["falta"], dict) and _falta_vale(x["falta"])))
            and isinstance(corredores, list) and len(corredores) <= 12
            and all(isinstance(c, dict) and set(c) - {"reloj", "viste", "mascota"} in ({"foto", "color"}, {"foto", "color", "turno"}) and type(c.get("reloj", False)) is bool and _foto_vale(c["foto"])
                    and ("viste" not in c or _viste_vale(c["viste"])) and ("mascota" not in c or _mascota_vale(c["mascota"]))
                    and type(c["color"]) is int and 1 <= c["color"] <= 12
                    and ("turno" not in c or (type(c["turno"]) is int and 0 <= c["turno"] < 12)) for c in corredores))


def _titular_vale(t) -> bool:
    """`ui.sencillo.viajes[].titular`: {etiqueta, pre, pre_n} and, with a distance, {cifra, unidad (km|mi), post}: fixed texts and a number; no person's name."""
    if not isinstance(t, dict) or set(t) not in ({"etiqueta", "pre", "pre_n"}, {"etiqueta", "pre", "pre_n", "cifra", "unidad", "post"}):
        return False
    return (all(type(v) is str and len(v) <= 160 for v in t.values()) and ("unidad" not in t or t["unidad"] in ("km", "mi"))
            and ("cifra" not in t or re.fullmatch(r"\d{1,6}(\.\d)?", t["cifra"]) is not None))


def _sencillo_vale(x) -> bool:
    """`ui.sencillo`: {viajes: [grupo {tipo, grupo_id, estado, admin, puede_elegir?, pausado? (True), linea?, titular?} | personal {tipo, estado, linea?, titular?}], puede_empezar, nuevo?};
    nada de nombres. `nuevo`: lo que ofrece «+ Nuevo viaje» (empezar, crear, unirme)."""
    if not isinstance(x, dict) or set(x) - {"nuevo"} != {"viajes", "puede_empezar"} or type(x["puede_empezar"]) is not bool or not isinstance(x["viajes"], list):
        return False
    if "nuevo" in x and not (isinstance(x["nuevo"], list) and len(x["nuevo"]) <= 3 and all(k in ("empezar", "crear", "unirme") for k in x["nuevo"])):
        return False

    def vale(v):
        if not isinstance(v, dict):
            return False
        if "titular" in v and not _titular_vale(v["titular"]):
            return False
        if v.get("tipo") == "grupo":
            return (set(v) - {"linea", "titular", "puede_elegir", "pausado"} == {"tipo", "grupo_id", "estado", "admin"} and type(v.get("puede_elegir", True)) is bool
                    and v.get("pausado", True) is True and (type(v.get("linea", "")) is str and len(v.get("linea", "")) <= 120) and type(v["grupo_id"]) is int and type(v["admin"]) is bool
                    and v["estado"] in ("en_camino", "llego", "sin_ruta"))
        return (v.get("tipo") == "personal" and set(v) - {"linea", "titular"} == {"tipo", "estado"} and type(v.get("linea", "")) is str and len(v.get("linea", "")) <= 120
                and v["estado"] in ("en_camino", "llego", "sin_ruta"))
    return len(x["viajes"]) <= 200 and all(vale(v) for v in x["viajes"])


def problemas_de_filas(datos, permitida: str | None = None) -> list:
    """Forbidden keys, unknown icons and URLs at any depth; `permitida` is the only URL accepted."""
    out = []

    def recorrer(o, ruta):
        if isinstance(o, dict):
            for k, v in o.items():
                if k in PROHIBIDAS:
                    out.append(f"clave prohibida: {ruta}/{k}")
                if k == "icono" and v is not None and v not in ICONOS:
                    out.append(f"ícono desconocido: {ruta}/{k} = {v!r}")
                recorrer(v, f"{ruta}/{k}")
        elif isinstance(o, list):
            for i, v in enumerate(o):
                recorrer(v, f"{ruta}[{i}]")
        elif isinstance(o, str) and o.startswith("http") and o != permitida and not (
                ruta.startswith("/ui/repo_estado/") and o.startswith(PREFIJOS_LIGAS)) and not re.fullmatch(
                r"/ui/viajes_grupo\[\d+\]/grupo", ruta):   # el nombre del grupo es texto libre: no puede tumbar Hoy
            out.append(f"URL en el JSON: {ruta}")
    recorrer(datos, "")
    return out


def problemas(datos: dict) -> list:
    out = []
    if not isinstance(datos, dict):
        return ["data.json no es un objeto"]
    faltan = OBLIGATORIAS - set(datos)
    sobran = set(datos) - CLAVES
    if faltan:
        out.append(f"faltan claves: {', '.join(sorted(faltan))}")
    if sobran:
        out.append(f"claves fuera de la lista blanca: {', '.join(sorted(sobran))}")
    permitida = (datos.get("ui") or {}).get("acciones_url")

    out.extend(problemas_de_filas(datos, permitida))
    for k, v in ((datos.get("ui") or {}).get("editar_manual") or {}).items():   # liga de editar lo registrado a mano: solo rutas propias
        if not re.fullmatch(r"m\d+", str(k)) or not re.fullmatch(r"(/a/\d+)?/actividad/\d+", str(v)):
            out.append(f"editar_manual no vale: {k}")
    recordatorio = (datos.get("ui") or {}).get("recordatorio_corrida")
    if recordatorio is not None:
        if not isinstance(recordatorio, dict) or set(recordatorio) != {"fecha", "url"}:
            out.append("recordatorio_corrida no vale")
        elif not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(recordatorio["fecha"])) or not re.fullmatch(
                rf"(/a/\d+)?/actividad/nueva\?tipo=correr&fecha={re.escape(str(recordatorio['fecha']))}", str(recordatorio["url"])):
            out.append("recordatorio_corrida no vale")
    pausa = (datos.get("ui") or {}).get("pausa")   # banner of an open pause: four texts and the own close route
    if pausa is not None and not (isinstance(pausa, dict) and set(pausa) == {"titulo", "boton", "confirma", "url"}
                                  and (pausa["url"] is None or re.fullmatch(r"(/a/\d+)?/plan/evento/[\w-]+/cerrar", str(pausa["url"])))):
        out.append("ui.pausa no vale")
    farewell = (datos.get("ui") or {}).get("tube_farewell")   # reminder to delete the GitHub copy: fixed shape, own route only
    if farewell is not None and not (isinstance(farewell, dict) and set(farewell) == {"texto", "guia", "luego"}
                                     and isinstance(farewell["guia"], dict) and farewell["guia"].get("url") == "/copia-github"):
        out.append("ui.tube_farewell no vale")
    viaje = (datos.get("ui") or {}).get("viaje")   # Tu viaje en Hoy: tres formas exactas, sin fechas
    if viaje is not None:
        tarjeta = {"estado", "ruta_id", "ruta", "sentido", "km", "total", "lugares", "foto"}
        formas = {"invitar": {"estado", "ocultar"}, "en_camino": tarjeta | {"pct", "falta"}, "llego": tarjeta}
        if not isinstance(viaje, dict) or set(viaje) - {"reloj", "paso", "viste", "mascota", "zona", "km_antes", "llegada", "version", "desde_hoy", "trae", "auto", "cambio", "orden", "base"} != formas.get(viaje.get("estado"), None):
            out.append("ui.viaje no vale")
        elif "lugares" in viaje and not (
                _lugares_valen(viaje["lugares"]) and _foto_vale(viaje["foto"])
                and viaje["sentido"] in ("ida", "regreso") and _version_vale(viaje)
                and ("falta" not in viaje or _falta_vale(viaje["falta"]))
                and ("zona" not in viaje or _zona_vale(viaje["zona"])) and ("mascota" not in viaje or _mascota_vale(viaje["mascota"]))
                and ("km_antes" not in viaje or (viaje["estado"] == "en_camino" and _km_antes_vale(viaje["km_antes"], viaje["km"])))
                and ("trae" not in viaje or (viaje["estado"] == "en_camino" and _trae_vale(viaje["trae"])))
                and ("auto" not in viaje or viaje["auto"] is True) and ("cambio" not in viaje or viaje["cambio"] is True)
                and (("orden" in viaje) == ("base" in viaje)) and ("orden" not in viaje or _orden_vale(viaje["orden"], viaje))
                and ("desde_hoy" not in viaje or (viaje["estado"] == "en_camino" and viaje["desde_hoy"] is True))
                and ("llegada" not in viaje or _llegada_vale(viaje["llegada"], viaje["estado"]))
                and ("paso" not in viaje or (_paso_vale(viaje["paso"]) or _premio_vale(viaje["paso"]))) and ("viste" not in viaje or (viaje["estado"] != "invitar" and _viste_vale(viaje["viste"])))):
            out.append("ui.viaje no vale")
    de_grupo = (datos.get("ui") or {}).get("viajes_grupo")   # los viajes de grupo en Hoy
    if de_grupo is not None and not (isinstance(de_grupo, list) and all(_viaje_grupo_vale(x) for x in de_grupo)):
        out.append("ui.viajes_grupo no vale")
    sencillo = (datos.get("ui") or {}).get("sencillo")   # modo sencillo: orden y estado de los viajes, solo ids y textos fijos
    if sencillo is not None and not _sencillo_vale(sencillo):
        out.append("ui.sencillo no vale")
    porques = (datos.get("ui") or {}).get("porques")   # ligas «¿Por qué?»: solo rutas propias de Aprende
    if porques is not None:
        lectura = lambda v: bool(re.fullmatch(r"/aprende/[a-z0-9-]+", str(v)))   # noqa: E731
        sesiones = porques.get("sesiones") if isinstance(porques, dict) else None
        if (not isinstance(sesiones, dict) or set(porques) != {"semaforo", "zonas", "descarga", "sesiones"}
                or not all(lectura(porques[k]) for k in ("semaforo", "zonas", "descarga"))
                or not all(re.fullmatch(r"\d+/[\w-]+", str(k)) and lectura(v) for k, v in sesiones.items())):
            out.append("ui.porques no vale")
    recent = datos.get("actividades_recientes")   # the latest activity rows (the walk above already covers their keys)
    if recent is not None and not (isinstance(recent, list) and len(recent) <= 3 and all(
            isinstance(row, dict) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(row.get("fecha"))) for row in recent)):
        out.append("actividades_recientes no vale")
    novedades = (datos.get("ui") or {}).get("novedades")   # «while you were away»: prizes and garments, `paso` shapes with fixed texts
    if novedades is not None and not (isinstance(novedades, list) and len(novedades) <= 60 and all(_novedad_vale(x) for x in novedades)):
        out.append("ui.novedades no vale")
    pendiente = (datos.get("ui") or {}).get("pendiente")   # the one thing waiting on Hoy: a text and an in-app link
    if pendiente is not None and not (isinstance(pendiente, dict) and set(pendiente) == {"tipo", "texto", "href"}
                                       and pendiente["tipo"] in ("mascota", "viaje", "grupo") and isinstance(pendiente["texto"], str)
                                       and re.fullmatch(r"#(monito/[a-z_]{3,20}|viaje/mio|juntos/\d+/viaje)", str(pendiente["href"]))):
        out.append("ui.pendiente no vale")
    ui_ = datos.get("ui") or {}   # letra (solo la propia persona): textos fijos, nunca libres
    if "letra" in ui_ and ui_["letra"] not in ("normal", "grande", "muy_grande"):
        out.append("ui.letra no vale")
    plan_ = datos.get("plan") or {}
    for w in (plan_.get("semanas") or []) + (plan_.get("calendario") or []):   # km estimados del plan: número o nulo, nunca texto ni ritmo
        for ruta, v in [("plan_km", w.get("plan_km"))] + [("km_est", x.get("km_est")) for x in w.get("sessions") or []]:
            if v is not None and (isinstance(v, bool) or not isinstance(v, (int, float))):
                out.append(f"{ruta} debe ser un número o nulo (semana {w.get('n')})")
    return out


def main() -> int:
    ruta = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "site" / "data.json"
    if not ruta.exists():
        print(f"ERROR: no existe {ruta}")
        return 1
    try:
        datos = json.loads(ruta.read_text())
    except json.JSONDecodeError as e:
        print(f"ERROR: {ruta} no es JSON válido: {e}")
        return 1
    fallas = problemas(datos)
    for f in fallas:
        print(f"ERROR: {f}")
    if not fallas:
        print(f"OK: {ruta} cumple la lista blanca ({ruta.stat().st_size / 1024:.1f} KB)")
    return 1 if fallas else 0


if __name__ == "__main__":
    sys.exit(main())
