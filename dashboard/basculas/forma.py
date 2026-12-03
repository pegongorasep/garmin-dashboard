"""Forma única de una medición InBody. `convertir` pasa la forma vieja (núcleo plano + bloques de la hoja) a la nueva:

    {"fecha", "hora"?, "nota"?, "bascula": "inbody120"|"570"|"generica"|"no_reconocida", "origen"?,
     <claves planas del catálogo, siempre números>,
     "rangos": {clave: [min, max]}, "pct": {clave: n}, "estimados": [clave]}

Las escalas y los rangos normales fijos de cada báscula viven en su template, no en la medición; si una medición vieja
trae unos distintos, se conservan: `rangos["<clave>:normal"]` y `escalas[<clave>]`. Las impedancias no se guardan.
Función pura e idempotente; conserva fecha, hora, nota y cualquier clave desconocida.
"""
import copy

from . import template

VISCERAL_FIJO = [1, 9]
BLOQUES = ("composicion", "musculo_grasa", "obesidad", "control_peso", "investigacion", "segmental_magra", "segmental_grasa",
           "grasa_visceral_rango")
_BARRA_CLAVE = {"peso": "peso_kg", "mme": "mme_kg", "masa_grasa": "masa_grasa_kg", "imc": "imc", "pgc": "pgc"}
SEGMENTOS = ("brazo_izq", "brazo_der", "tronco", "pierna_izq", "pierna_der")


def _barras_fijas(id_bascula: str) -> dict:
    """{clave: {escala, normal}} de las barras del template."""
    t = template(id_bascula) or {}
    return {f["clave"]: f for g in t.get("grupos", []) if g.get("tipo") == "barras" for f in g["filas"]}


def convertir(med: dict) -> dict:
    """Medición en forma nueva (copia; no toca la original). Idempotente."""
    m = copy.deepcopy(med)
    if not any(k in m for k in BLOQUES):
        m.setdefault("bascula", "generica")
        return m
    m.setdefault("bascula", "inbody120" if any(k != "grasa_visceral_rango" and k in m for k in BLOQUES) else "generica")
    fijas = _barras_fijas(m["bascula"])
    rangos, pct, est = dict(m.get("rangos") or {}), dict(m.get("pct") or {}), list(m.get("estimados") or [])
    escalas = dict(m.get("escalas") or {})

    def plano(clave, v):
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            m.setdefault(clave, v)

    for bloque in ("composicion", "investigacion"):
        for k, v in (m.pop(bloque, None) or {}).items():
            if isinstance(v, (list, tuple)) and v:
                plano(k, v[0])
                if len(v) >= 3 and v[1] is not None and v[2] is not None:
                    rangos.setdefault(k, [v[1], v[2]])
            else:
                plano(k, v)
    for bloque, claves in (("musculo_grasa", ("peso", "mme", "masa_grasa")), ("obesidad", ("imc", "pgc"))):
        for i, d in (m.pop(bloque, None) or {}).items():
            k = _BARRA_CLAVE.get(i, i)
            if not isinstance(d, dict):
                continue
            plano(k, d.get("valor"))
            if d.get("pct") is not None:
                pct.setdefault(k, d["pct"])
            if d.get("pct_estimado") and k not in est:
                est.append(k)
            fija = fijas.get(k)
            if d.get("normal") is not None and (not fija or list(d["normal"]) != list(fija["normal"])):
                rangos[f"{k}:normal"] = d["normal"]
            if d.get("escala") is not None and (not fija or list(d["escala"]) != list(fija["escala"])):
                escalas[k] = d["escala"]
    for k, v in (m.pop("control_peso", None) or {}).items():
        plano(k, v)
    for bloque, prefijo in (("segmental_magra", "magra"), ("segmental_grasa", "grasa")):
        for seg, v in (m.pop(bloque, None) or {}).items():
            clave = f"{prefijo}_{seg}_kg"
            if isinstance(v, (list, tuple)) and v:
                plano(clave, v[0])
                if len(v) > 1 and v[1] is not None:
                    pct.setdefault(clave, v[1])
            else:
                plano(clave, v)
    visc = m.pop("grasa_visceral_rango", None)
    if visc and list(visc) != VISCERAL_FIJO:
        rangos.setdefault("grasa_visceral", list(visc))
    for nombre, valor in (("rangos", rangos), ("pct", pct), ("estimados", est), ("escalas", escalas)):
        if valor:
            m[nombre] = valor
        else:
            m.pop(nombre, None)
    return m
