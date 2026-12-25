"""Vestuario del monito (docs/PLAN_VESTUARIO.md): qué ganó una persona y qué lleva puesto. Puro: sin consultas ni reloj.
El catálogo sale de `viaje.vestuario(zona)`; la web solo le pasa los lugares cruzados."""
from dashboard import i18n
from viaje import IDIOMA_BASE, RANURAS, vestuario


def coleccion(zona: str, lugares_cruzados) -> list:
    """Las cosas ganadas en `zona`, en orden de cuándo se ganaron (la más vieja primero; si empatan, el orden del catálogo).
    `lugares_cruzados`: ids de lugar o pares (id, fecha); sin fecha, el orden dado es el orden de ganar. Lo que no es de la zona (la salida,
    otro país) no da nada y cada cosa sale una sola vez (con su fecha más vieja). -> [{cosa, lugar, ranura, sobre, fecha}]"""
    cat = vestuario(zona)
    vistas: dict = {}
    for n, x in enumerate(lugares_cruzados):
        lid, fecha = x if isinstance(x, (tuple, list)) else (x, None)
        entrada = cat["lugares"].get(lid)
        if entrada is None:
            continue
        cosa = entrada["cosa"]
        c = cat["cosas"][cosa]
        clave = (fecha is None, fecha or 0, 0 if fecha is not None else n, c["orden"])
        if cosa not in vistas or clave < vistas[cosa][0]:
            vistas[cosa] = (clave, {"cosa": cosa, "lugar": lid, "ranura": c["ranura"], "sobre": c["sobre"], "fecha": fecha})
    return [v for _, v in sorted(vistas.values(), key=lambda t: t[0])]


def coleccion_por_numero(zona: str, premios_ganados) -> list:
    """The same as `coleccion` for an ordered trip, where the things come by number of stamps (`dashboard.premios.POR_SELLOS`): the «places» are
    the clothing prize keys, so `premios_ganados` = [(prize key, the day it was won)]."""
    return coleccion(zona, premios_ganados)


def ultima_de(coleccion: list) -> dict:
    """{ranura: id de la cosa ganada más nueva de esa ranura} (la que se pone sola). Las mejoras no cuentan (no tienen ranura propia)."""
    return {c["ranura"]: c["cosa"] for c in coleccion if c["ranura"] is not None}


def puesto(coleccion: list, elecciones: dict | None = None) -> list:
    """Los ids de cosa que lleva el monito, en el orden en que se pintan (por ranura; cada mejora justo después de su base).
    - Una cosa por ranura: la más nueva de la colección (la última de la lista).
    - `elecciones` {ranura: {"cosa": id o None, "ultima": id}}: pone una cosa anterior de esa ranura o la quita (None). Solo cuenta si
      `ultima` (la más nueva al elegir) sigue siendo la más nueva: si llegó otra, lo nuevo se pone solo. Lo que no cuadra (cosa que no
      se ganó, una mejora, de otra ranura, ranura rara) se ignora.
    - Una mejora (`sobre`) va solo si su base va puesta (también en cadena: concha dorada sobre concha sobre mochila); quitar o cambiar la base la quita."""
    elecciones = elecciones or {}
    ranuras = ultima_de(coleccion)
    nuevas = dict(ranuras)
    ganadas = {c["cosa"]: c for c in coleccion}
    for r, e in elecciones.items():
        if r not in RANURAS or not isinstance(e, dict) or e.get("ultima") != nuevas.get(r):
            continue
        cosa = e.get("cosa")
        if cosa is None:
            ranuras.pop(r, None)
        elif cosa in ganadas and ganadas[cosa]["ranura"] == r:
            ranuras[r] = cosa
    bases = [ranuras[r] for r in RANURAS if r in ranuras]
    mejoras = [c for c in coleccion if c["sobre"] is not None]
    puestas = set(bases)
    cambio = True
    while cambio:   # una mejora entra cuando su base ya entró
        cambio = False
        for c in mejoras:
            if c["cosa"] not in puestas and c["sobre"] in puestas:
                puestas.add(c["cosa"])
                cambio = True
    out: list = []

    def poner(cosa):
        out.append(cosa)
        for c in mejoras:
            if c["sobre"] == cosa and c["cosa"] in puestas:
                poner(c["cosa"])

    for cosa in bases:
        poner(cosa)
    return out


def _ultimo(zona: str, vista: dict, km: float, sentido: str) -> tuple | None:
    """(stop, its vestuario entry) of the last place that gives a thing and was crossed with `km` advanced; None in the return trip."""
    if sentido == "regreso":
        return None
    lugares = vestuario(zona)["lugares"]
    for p in reversed(vista["paradas"]):
        if p["km"] <= km + 1e-6 and p["id"] in lugares:
            return p, lugares[p["id"]]
    return None


def paso(zona: str, vista: dict, km: float, idioma: str = IDIOMA_BASE, sentido: str = "ida") -> dict | None:
    """Lo que dice el globito de «cosa nueva»: la cosa del último lugar que la ruta (`vista`, ya en su sentido) cruzó con `km` avanzados.
    Da cosa todo lugar menos la salida, también el destino; el regreso no da nada. -> {cosa, nombre (ya escrito en `idioma`), dato, lugar (nombre del lugar como en `lugares[].nombre`)} o None.
    Nunca el id del lugar ni fechas."""
    hallado = _ultimo(zona, vista, km, sentido)
    if hallado is None:
        return None
    p, x = hallado
    # `lugar` is the stop's name exactly as `lugares_de` shows it on the card (same source, `p["nombre"]`)
    return {"cosa": x["cosa"], "nombre": i18n.t(f"viaje.cosa.{x['cosa']}", idioma), "dato": x["dato_en"] if idioma == "en" else x["dato"], "lugar": p["nombre"]}


def paso_id(zona: str, vista: dict, km: float, sentido: str = "ida") -> str | None:
    """The id of the place `paso` talks about (for server-side lookups only; it never goes into the output)."""
    hallado = _ultimo(zona, vista, km, sentido)
    return None if hallado is None else hallado[0]["id"]


def _num(x: float) -> str:
    return str(int(x)) if float(x).is_integer() else f"{x:.1f}"


def lugar_info(zona: str, lid: str, km_lugar: float, km: float, idioma: str = IDIOMA_BASE, sentido: str = "ida") -> dict:
    """Lo que dice el globito de una ciudad al tocarla (ya escrito en `idioma`), con `km` avanzados en ese sentido y la ciudad en `km_lugar`
    de la salida de ese sentido. -> {dato?, nota?}: `dato` = la frase de su cosa; `nota` = «Aquí ganaste: <cosa>» si ya pasó (solo en la ida),
    «Llegas en N km» si falta; la salida (km 0) no lleva nota. Nunca el id del lugar ni fechas."""
    x = vestuario(zona)["lugares"].get(lid)
    out: dict = {}
    if x:
        out["dato"] = x["dato_en"] if idioma == "en" else x["dato"]
    if km_lugar <= 1e-6:
        return out
    if km_lugar <= km + 1e-6:
        if x and sentido != "regreso":
            out["nota"] = i18n.t("viaje.lugar_gano", idioma, cosa=i18n.t(f"viaje.cosa.{x['cosa']}", idioma))
    else:
        out["nota"] = i18n.t("viaje.lugar_llegas", idioma, km=_num(round(km_lugar - km, 1)))
    return out
