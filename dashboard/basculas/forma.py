"""Forma única de una medición InBody. `convertir` pasa la forma vieja (núcleo plano + bloques de la hoja) a la nueva:

    {"fecha", "hora"?, "nota"?, "bascula": "inbody120"|"570"|"generica"|"no_reconocida", "origen"?,
     <claves planas del catálogo, siempre números>,
     "rangos": {clave: [min, max]}, "pct": {clave: n}, "estimados": [clave]}

Las escalas y los rangos normales fijos de cada báscula viven en su template, no en la medición; si una medición vieja
trae unos distintos, se conservan: `rangos["<clave>:normal"]` y `escalas[<clave>]`. Las impedancias no se guardan.
El rango normal del % de grasa (`pgc`) no es fijo: depende de la persona y se guarda como `rangos["pgc"]` (un
`rangos["pgc:normal"]` viejo pasa ahí). Función pura e idempotente; conserva fecha, hora, nota y cualquier clave desconocida.
"""
import copy

from . import template

VISCERAL_FIJO = [1, 9]
BLOQUES = ("composicion", "musculo_grasa", "obesidad", "control_peso", "investigacion", "segmental_magra", "segmental_grasa",
           "grasa_visceral_rango")
_BARRA_CLAVE = {"peso": "peso_kg", "mme": "mme_kg", "masa_grasa": "masa_grasa_kg", "imc": "imc", "pgc": "pgc"}
NORMAL_PERSONAL = ("pgc",)   # barras cuya franja normal sale del rango personal de la hoja (`rangos[clave]`), no del template
SEGMENTOS = ("brazo_izq", "brazo_der", "tronco", "pierna_izq", "pierna_der")


def _barras_fijas(id_bascula: str) -> dict:
    """{clave: {escala, normal}} de las barras del template."""
    t = template(id_bascula) or {}
    return {f["clave"]: f for g in t.get("grupos", []) if g.get("tipo") == "barras" for f in g["filas"]}


def _normal_personal(m: dict) -> None:
    """`rangos["<clave>:normal"]` de una clave de `NORMAL_PERSONAL` pasa a `rangos["<clave>"]` (si no existe ya)."""
    rangos = m.get("rangos")
    if isinstance(rangos, dict) and any(f"{k}:normal" in rangos for k in NORMAL_PERSONAL):
        rangos = dict(rangos)
        for k in NORMAL_PERSONAL:
            viejo = rangos.pop(f"{k}:normal", None)
            if viejo is not None:
                rangos.setdefault(k, viejo)
        m["rangos"] = rangos


def restaurar_pgc_normal(med: dict) -> dict:
    """Copia de la medición; si es de la InBody120 con hoja completa (`pct` de peso, mme o masa grasa) y trae `pgc` pero no
    `rangos["pgc"]`, lo pone en [10, 20] (el fijo del template viejo, que la conversión G1 no guardó). Idempotente."""
    m = copy.deepcopy(med)
    pct, rangos = m.get("pct"), m.get("rangos")
    if (m.get("bascula") == "inbody120" and isinstance(pct, dict) and m.get("pgc") is not None
            and any(pct.get(k) is not None for k in ("peso_kg", "mme_kg", "masa_grasa_kg"))
            and not (isinstance(rangos, dict) and rangos.get("pgc"))):
        m["rangos"] = {**(rangos if isinstance(rangos, dict) else {}), "pgc": [10, 20]}
    return m


def pct_de_barras(med: dict, tpl: dict | None) -> dict:
    """{clave: %} de las barras de peso y masa grasa que no traen `pct` pero sí su rango personal: el % es valor / estándar,
    con estándar = mínimo del rango / (inicio de la franja normal fija del template / 100). No se marca estimado. Solo actúa si
    el template trae `pct_barras: calcular_de_rangos`."""
    if (tpl or {}).get("pct_barras") != "calcular_de_rangos":
        return {}   # solo con la marca explícita del template (la 570 estima; la genérica no tiene barras)
    rangos, pct = med.get("rangos") or {}, med.get("pct") or {}
    out = {}
    for g in (tpl or {}).get("grupos", []):
        if g.get("tipo") != "barras" or g.get("id") != "musculo_grasa":
            continue
        for f in g["filas"]:
            k, normal, par, v = f["clave"], f.get("normal"), rangos.get(f["clave"]), med.get(f["clave"])
            if (pct.get(k) is not None or not normal or not normal[0] or not isinstance(v, (int, float)) or isinstance(v, bool)
                    or not isinstance(par, (list, tuple)) or len(par) != 2 or not isinstance(par[0], (int, float)) or par[0] <= 0):
                continue
            out[k] = round(v / (par[0] / (normal[0] / 100)) * 100)
    return out


def convertir(med: dict) -> dict:
    """Medición en forma nueva (copia; no toca la original). Idempotente."""
    m = copy.deepcopy(med)
    _normal_personal(m)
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
            if d.get("normal") is not None and k in NORMAL_PERSONAL:
                rangos.setdefault(k, list(d["normal"]))
            elif d.get("normal") is not None and (not fija or list(d["normal"]) != list(fija["normal"])):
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
