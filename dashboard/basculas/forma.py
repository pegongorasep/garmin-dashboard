"""Forma única de una medición InBody. `convertir` pasa la forma vieja (núcleo plano + bloques de la hoja) a la nueva:

    {"fecha", "hora"?, "nota"?, "bascula"?: etiqueta («InBody 270»), "origen"?,
     <claves planas del catálogo, siempre números>,
     "rangos": {clave: [min, max]}, "pct": {clave: n}, "estimados": [clave]}

Las escalas y los rangos normales fijos de las barras viven en el acomodo único, no en la medición; si una medición trae unos
distintos, se conservan: `rangos["<clave>:normal"]` y `escalas[<clave>]`. Las impedancias no se guardan.
El rango normal del % de grasa (`pgc`) no es fijo: depende de la persona y se guarda como `rangos["pgc"]` (un
`rangos["pgc:normal"]` viejo pasa ahí). Función pura e idempotente; conserva fecha, hora, nota y cualquier clave desconocida.
"""
import copy

from . import barras, etiqueta

VISCERAL_FIJO = [1, 9]
BLOQUES = ("composicion", "musculo_grasa", "obesidad", "control_peso", "investigacion", "segmental_magra", "segmental_grasa",
           "grasa_visceral_rango")
_BARRA_CLAVE = {"peso": "peso_kg", "mme": "mme_kg", "masa_grasa": "masa_grasa_kg", "imc": "imc", "pgc": "pgc"}
NORMAL_PERSONAL = ("pgc",)   # barras cuya franja normal sale del rango personal de la hoja (`rangos[clave]`), no del acomodo
SEGMENTOS = ("brazo_izq", "brazo_der", "tronco", "pierna_izq", "pierna_der")
BARRAS_KG = ("peso_kg", "mme_kg", "masa_grasa_kg")   # barras en % del estándar: con su rango en kg el % es exacto
_BASCULA_VIEJA = "InBody 120"   # la forma vieja (bloques de la hoja) solo se capturó de esa báscula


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


def _etiquetar(m: dict) -> None:
    """`bascula` queda como etiqueta limpia (un id viejo se traduce); sin etiqueta, sin la clave."""
    if "bascula" in m:
        e = etiqueta(m.pop("bascula"))
        if e:
            m["bascula"] = e


def restaurar_pgc_normal(med: dict) -> dict:
    """Copia de la medición; si es de la InBody 120 (id viejo o etiqueta) con hoja completa (`pct` de peso, mme o masa grasa) y
    trae `pgc` pero no `rangos["pgc"]`, lo pone en [10, 20] (el fijo de su regla vieja, que la conversión G1 no guardó).
    Idempotente."""
    m = copy.deepcopy(med)
    pct, rangos = m.get("pct"), m.get("rangos")
    if (etiqueta(m.get("bascula")) == _BASCULA_VIEJA and isinstance(pct, dict) and m.get("pgc") is not None
            and any(pct.get(k) is not None for k in BARRAS_KG) and not (isinstance(rangos, dict) and rangos.get("pgc"))):
        m["rangos"] = {**(rangos if isinstance(rangos, dict) else {}), "pgc": [10, 20]}
    return m


def _numero(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def pct_de_barras(med: dict) -> dict:
    """{clave: %} exacto de cada barra en kg cuya medición trae su rango personal: valor / estándar, con estándar = mínimo del
    rango / (inicio de la franja normal / 100). Solo devuelve las que no tienen `pct` o lo tienen estimado (quien lo aplica debe
    quitarlas de `estimados`): un % impreso en la hoja no se pisa. Sin rango no se calcula (lo estima quien lee la barra)."""
    rangos, pct, estimados = med.get("rangos") or {}, med.get("pct") or {}, med.get("estimados") or []
    out = {}
    for k in BARRAS_KG:
        v, par = med.get(k), rangos.get(k)
        normal = rangos.get(f"{k}:normal") or barras()[k]["normal"]
        if ((pct.get(k) is not None and k not in estimados) or not _numero(v) or not isinstance(par, (list, tuple))
                or len(par) != 2 or not _numero(par[0]) or par[0] <= 0 or not normal[0]):
            continue
        out[k] = round(v / (par[0] / (normal[0] / 100)) * 100)
    return out


def con_pct_de_barras(med: dict) -> dict:
    """La medición (copia superficial) con los `pct` exactos puestos y fuera de `estimados`."""
    exactos = pct_de_barras(med)
    if not exactos:
        return med
    return {**med, "pct": {**(med.get("pct") or {}), **exactos},
            "estimados": [k for k in med.get("estimados") or [] if k not in exactos]}


def convertir(med: dict) -> dict:
    """Medición en forma nueva (copia; no toca la original). Idempotente."""
    m = copy.deepcopy(med)
    _normal_personal(m)
    if not any(k in m for k in BLOQUES):
        _etiquetar(m)
        return m
    if "bascula" not in m and any(k != "grasa_visceral_rango" and k in m for k in BLOQUES):
        m["bascula"] = _BASCULA_VIEJA
    _etiquetar(m)
    fijas = barras()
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
