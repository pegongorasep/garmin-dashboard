"""Composición corporal y hoja InBody."""

from dashboard.basculas import GENERICA, NO_RECONOCIDA, catalogo, template, template_de
from dashboard.basculas.forma import NORMAL_PERSONAL, SEGMENTOS, VISCERAL_FIJO, convertir
from dashboard.i18n import tt


# colores de zona por fila [bajo, normal, alto] (nombres de `aviso`/`bien`/`mal`; el sitio los pinta con tokens). En la masa
# muscular esquelética «alto» también es bueno: más músculo no es malo.
COLORES = ["aviso", "bien", "mal"]
ALTO_BUENO = ("mme_kg",)


def nombre_bascula(id_) -> str:
    """Nombre legible de la báscula de una medición: "" para la genérica (sin dato), «báscula no reconocida» para
    `no_reconocida`, el nombre del template para el resto."""
    if not id_ or id_ == GENERICA:
        return ""
    if id_ == NO_RECONOCIDA:
        return tt("motor.ib.no_reconocida")
    t = template(id_)
    return t["nombre"] if t else ""


def _medicion(x: dict) -> dict:
    """Una medición InBody para publicar (lista blanca: sin nota ni hora); masa grasa calculada si falta."""
    grasa = x.get("masa_grasa_kg")
    out = {"fecha": x["fecha"], "peso_kg": x["peso_kg"], "mme_kg": x["mme_kg"], "pgc": x["pgc"],
           "masa_grasa_kg": grasa if grasa is not None else round(x["peso_kg"] * x["pgc"] / 100, 1)}
    for k in ("puntuacion", "grasa_visceral"):
        if x.get(k) is not None:
            out[k] = x[k]
    if nombre_bascula(x.get("bascula")):
        out["bascula"] = nombre_bascula(x["bascula"])
    return out


def pos_escala(valor: float, escala: list) -> float:
    """Dónde cae `valor` en una escala de la hoja InBody, de 0 a 1. Los ticks ocupan el mismo ancho (la escala de
    grasa no es lineal) y dentro de cada tramo se interpola; fuera de la escala se recorta a los extremos."""
    n = len(escala) - 1
    if valor <= escala[0]:
        return 0.0
    if valor >= escala[-1]:
        return 1.0
    i = max(k for k in range(n) if escala[k] <= valor)
    return round((i + (valor - escala[i]) / (escala[i + 1] - escala[i])) / n, 4)


def zona_rango(valor: float, normal: list) -> str:
    """"bajo", "normal" o "alto" según el rango normal [min, max] (los bordes cuentan como normal)."""
    return "bajo" if valor < normal[0] else "alto" if valor > normal[1] else "normal"


def _rango_ok(r) -> bool:
    return (isinstance(r, (list, tuple)) and len(r) == 2 and all(isinstance(v, (int, float)) and not isinstance(v, bool) for v in r))


def _g(v) -> str:
    return f"{v:g}"


def texto_normal(clave: str, unidad: str, d: dict, personal) -> str:
    """El renglón «Normal: …» de una barra. Con el rango personal de la medición (en kg, o % de grasa): en su unidad; si
    no, el de la regla (% de tu estándar, o IMC sin unidad). Sin ningún rango: ""."""
    if _rango_ok(personal):
        return tt("motor.ib.normal_u", a=_g(personal[0]), b=_g(personal[1]), u=unidad)
    if not _rango_ok(d.get("normal")):
        return ""
    a, b = _g(d["normal"][0]), _g(d["normal"][1])
    return tt("motor.ib.normal_pct", a=a, b=b) if d.get("pct") is not None else tt("motor.ib.normal_n", a=a, b=b)


def _barra_inbody(id_: str, nombre: str, unidad: str, d: dict, valor_pos: float, valor_txt: float, alto_bueno: bool = False,
                  personal=None, clave: str = "") -> dict:
    out = {"id": id_, "nombre": nombre, "unidad": unidad, "valor": valor_txt, "escala": d["escala"],
           "pos": pos_escala(valor_pos, d["escala"]), "normal_txt": texto_normal(clave, unidad, d, personal)}
    if d.get("normal"):   # sin rango normal (el % de grasa sin el rango de la hoja): sin franja ni zona
        out.update({"normal": d["normal"], "normal_pos": [pos_escala(d["normal"][0], d["escala"]), pos_escala(d["normal"][1], d["escala"])],
                    "zona": zona_rango(valor_pos, d["normal"]), "colores": COLORES[:2] + ["bien" if alto_bueno else COLORES[2]]})
        out["zona_color"] = out["colores"][["bajo", "normal", "alto"].index(out["zona"])]
        if alto_bueno:
            out["alto_bueno"] = True
    if d.get("pct") is not None:
        out["pct"] = d["pct"]
    if d.get("pct_estimado"):
        out["estimado"] = True
    return out


# clave de rango -> sufijo de su nombre en el catálogo del motor (`motor.ib.<x>`)
_NOMBRE = {"tmb_kcal": "tmb", "cintura_cadera": "cintura_cadera", "grado_obesidad_pct": "grado_obesidad", "agua_l": "agua",
           "proteinas_kg": "proteinas", "minerales_kg": "minerales", "masa_grasa_kg": "masa_grasa", "peso_kg": "peso"}
_GRUPO = {"investigacion": "motor.ib.g_investigacion", "composicion": "motor.ib.g_composicion"}


def _unidad(clave: str) -> str:
    return catalogo()["claves"][clave]["unidad"]


def hoja_inbody(med: dict) -> dict:
    """Lo que pinta la hoja InBody de una medición (todo precalculado), armada desde la forma nueva y el template de su
    báscula: análisis músculo-grasa, obesidad, rangos, control de peso, investigación, composición y segmental. Cada parte
    se omite si la medición no la trae."""
    med = convertir(med)
    rangos, pct, estimados = med.get("rangos") or {}, med.get("pct") or {}, med.get("estimados") or []
    out = {"fecha": med["fecha"]}
    lista = []
    for g in template_de(med).get("grupos", []):
        tipo, claves = g["tipo"], g.get("claves", [])
        if tipo == "barras":
            filas = []
            for f in g["filas"]:
                k, v = f["clave"], med.get(f["clave"])
                if v is None or (g["id"] == "musculo_grasa" and pct.get(k) is None):
                    continue
                normal = rangos.get(k) if k in NORMAL_PERSONAL else rangos.get(f"{k}:normal", f.get("normal"))
                d = {"escala": (med.get("escalas") or {}).get(k, f["escala"]), "normal": normal}
                if g["id"] == "musculo_grasa":
                    d["pct"], d["pct_estimado"] = pct[k], k in estimados
                filas.append(_barra_inbody(f["id"], tt(f"motor.ib.{f['id']}"), _unidad(k), d,
                                           d["pct"] if "pct" in d else v, v, alto_bueno=k in ALTO_BUENO, personal=rangos.get(k), clave=k))
            if filas:
                out[g["salida"]] = filas
        elif tipo == "rangos":
            con = [k for k in claves if med.get(k) is not None and k in rangos]
            for k in con:
                v, (lo, hi) = med[k], rangos[k]
                lista.append({"grupo": tt(_GRUPO[g["id"]]), "nombre": tt(f"motor.ib.{_NOMBRE[k]}"), "unidad": _unidad(k),
                              "valor": v, "min": lo, "max": hi, "zona": zona_rango(v, [lo, hi])})
            if con:
                out[g["salida"]] = {k: [med[k], *rangos[k]] for k in con}
        elif tipo == "valores":
            vals = {k: med[k] for k in claves if med.get(k) is not None}
            if vals:
                out[g["salida"]] = vals
        elif tipo == "segmental":
            seg = {s: [med[f"{g['prefijo']}_{s}_{g['sufijo']}"], pct[f"{g['prefijo']}_{s}_{g['sufijo']}"]] for s in SEGMENTOS
                   if med.get(f"{g['prefijo']}_{s}_{g['sufijo']}") is not None and f"{g['prefijo']}_{s}_{g['sufijo']}" in pct}
            if seg:
                out[g["salida"]] = seg
    if lista:
        out["rangos"] = lista
    if len(out) > 1 and nombre_bascula(med.get("bascula")):
        out["bascula"] = nombre_bascula(med["bascula"])
    return out


def composicion(inbody):
    """Composición corporal: mediciones por fecha, prime, última con deltas y meta de superar el prime, más lo de la
    hoja InBody (barras, historial, puntuación, visceral y secciones extra). None sin datos."""
    if not inbody or not inbody.get("mediciones"):
        return None
    crudas = sorted((convertir(x) for x in inbody["mediciones"]), key=lambda x: x["fecha"])   # cualquier fuente: forma nueva
    meds = [_medicion(x) for x in crudas]   # `crudas` ya va por fecha
    ids = [x.get("bascula") or GENERICA for x in crudas]
    prime = next((x for x in meds if x["fecha"] == inbody.get("prime")), None) or min(meds, key=lambda x: x["pgc"])
    ultima, previa = meds[-1], (meds[-2] if len(meds) > 1 else None)
    delta = lambda k: None if previa is None else round(ultima[k] - previa[k], 1)  # noqa: E731
    rango = next((x["rangos"]["grasa_visceral"] for x in reversed(crudas) if (x.get("rangos") or {}).get("grasa_visceral")),
                 list(VISCERAL_FIJO))
    out = {"mediciones": meds,
           "prime": {k: prime[k] for k in ("fecha", "pgc", "mme_kg", "peso_kg", "masa_grasa_kg")},
           "ultima": {**ultima, "delta_pgc": delta("pgc"), "delta_mme": delta("mme_kg"), "delta_peso": delta("peso_kg")},
           "meta": {"faltan_pgc": max(0.0, round(ultima["pgc"] - prime["pgc"], 1)),
                    "mme_ok": ultima["mme_kg"] >= prime["mme_kg"],
                    "faltan_mme": max(0.0, round(prime["mme_kg"] - ultima["mme_kg"], 1))},
           "visceral_rango": rango,
           "historial": [{"fecha": x["fecha"], "peso_kg": x["peso_kg"], "mme_kg": x["mme_kg"], "pgc": x["pgc"],
                          "es_prime": x["fecha"] == prime["fecha"],
                          **({"bascula": x["bascula"]} if x.get("bascula") else {}),
                          **({"cambia_bascula": True} if i and ids[i] != ids[i - 1] else {})} for i, x in enumerate(meds)]}
    # puntuación: todas las mediciones desde la primera con puntos; las que no la tienen van con puntos None (hueco)
    con = [i for i, x in enumerate(meds) if x.get("puntuacion") is not None]
    if con:
        out["puntuacion"], previo = [], None
        for x in meds[con[0]:]:
            p = x.get("puntuacion")
            out["puntuacion"].append({"fecha": x["fecha"], "puntos": p,
                                      "delta": p - previo if p is not None and previo is not None else None})
            previo = p if p is not None else previo
    visc = next((x for x in reversed(meds) if x.get("grasa_visceral") is not None), None)
    if visc:
        out["visceral"] = {"fecha": visc["fecha"], "valor": visc["grasa_visceral"], "rango": rango,
                           "zona": zona_rango(visc["grasa_visceral"], rango)}
    hoja = next((h for h in (hoja_inbody(x) for x in reversed(crudas)) if len(h) > 1), None)   # la más reciente con datos de hoja
    if hoja:
        out["hoja"] = hoja
    return out
