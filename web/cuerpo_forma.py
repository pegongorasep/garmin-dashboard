"""InBody por báscula (lógica pura, sin I/O): los campos de cada template para el formulario, la medición en forma única
a partir de lo escrito, la regla de origen y la tabla de «Datos guardados». Los templates están en `dashboard/basculas/`."""
from datetime import date, timedelta

from dashboard import basculas
from dashboard.basculas import GENERICA, NO_RECONOCIDA
from dashboard.basculas.forma import pct_de_barras

from .errores import ErrorT

OBLIGATORIOS = ("peso_kg", "pgc", "mme_kg")
ORIGENES = ("manual", "foto", "csv")   # de peor a mejor: csv > foto > manual
EJEMPLOS = ("peso_kg", "pgc", "mme_kg", "masa_grasa_kg", "grasa_visceral", "puntuacion", "agua_l", "tmb_kcal", "altura_cm", "imc")
META = ("fecha", "hora", "nota", "bascula", "origen", "rangos", "pct", "estimados", "escalas")
ORDEN_SELECTOR = ("inbody120", "570", GENERICA)


def id_bascula(v) -> str:
    """Un id de báscula válido (template o `no_reconocida`); cualquier otra cosa es la genérica."""
    v = str(v or "").strip()
    return v if v == NO_RECONOCIDA or basculas.template(v) else GENERICA


def template_de_id(id_) -> dict:
    return basculas.template(id_) or basculas.templates()[GENERICA]


def nombre_bascula(id_, t) -> str:
    if id_ == NO_RECONOCIDA:
        return t("cform.no_reconocida")
    if id_ == GENERICA or not basculas.template(id_):
        return t("cform.generica")
    return basculas.template(id_)["nombre"]


def opciones_bascula(t) -> list[tuple[str, str]]:
    return [(i, nombre_bascula(i, t)) for i in ORDEN_SELECTOR if basculas.template(i)]


def origen_de(v, defecto="manual") -> str:
    return v if v in ORIGENES else defecto


def rango_origen(o) -> int:
    return ORIGENES.index(o) if o in ORIGENES else 0


def campos_de(tpl: dict) -> list[tuple[str, list[dict]]]:
    """[(grupo, [campo])] en el orden de la hoja; campo = {clave, rango, pct, obligatorio, unidad, ejemplo}."""
    cat = basculas.catalogo()["claves"]
    grupos: dict[str, list[dict]] = {}
    for c in sorted(tpl.get("campos", []), key=lambda c: c.get("orden", 0)):
        grupos.setdefault(c.get("grupo") or "nucleo", []).append({
            "clave": c["clave"], "rango": bool(c.get("rango")), "pct": bool(c.get("pct")), "obligatorio": c["clave"] in OBLIGATORIOS,
            "unidad": (cat.get(c["clave"]) or {}).get("unidad", ""), "ejemplo": c["clave"] in EJEMPLOS})
    return list(grupos.items())


def valores_form(med: dict) -> dict:
    """La medición en forma única, plana para el formulario: `<clave>`, `<clave>_min`, `<clave>_max`, `<clave>_pct`."""
    out = {k: v for k, v in med.items() if k not in ("rangos", "pct", "estimados", "escalas") and not isinstance(v, (dict, list))}
    for k, par in (med.get("rangos") or {}).items():
        if isinstance(par, (list, tuple)) and len(par) == 2 and ":" not in k:
            out[f"{k}_min"], out[f"{k}_max"] = par
    for k, v in (med.get("pct") or {}).items():
        out[f"{k}_pct"] = v
    if med.get("estimados"):
        out["estimados"] = ",".join(med["estimados"])   # va en un campo oculto del formulario
    for k, esc in (med.get("escalas") or {}).items():   # la regla leída de la hoja (p. ej. la del % de grasa de la 570)
        if isinstance(esc, (list, tuple)):
            out[f"escala_{k}"] = ",".join(str(x) for x in esc)
    return out


def _escala(v) -> list | None:
    """La regla escrita en un campo oculto («8,13,18,...»): lista creciente de al menos 5 números; None si no sirve."""
    try:
        n = [float(x) for x in str(v or "").split(",") if x.strip()]
    except ValueError:
        return None
    ok = len(n) >= 5 and all(a < b for a, b in zip(n, n[1:])) and all(0 <= x <= 1000 for x in n)
    return [_limpio(x) for x in n] if ok else None


def _numero(f, nombre_campo: str, clave: str) -> float | None:
    """El número escrito (coma o punto); None si está vacío."""
    v = str(f.get(nombre_campo, "") or "").strip().replace(",", ".")
    if not v:
        return None
    try:
        n = float(v)
    except ValueError:
        raise ErrorT("err.numero", nombre="@ib.c." + clave) from None
    if n != n or n in (float("inf"), float("-inf")):
        raise ErrorT("err.numero", nombre="@ib.c." + clave)
    return n


def _limpio(n: float):
    return int(n) if n == int(n) else n


def medicion_desde_form(f, previa: dict | None = None) -> dict:
    """Medición nueva en forma única = la previa (conserva lo que el formulario no maneja) + lo escrito, según el template
    elegido (`bascula`). Truena con `ErrorT` (clave i18n) si algo no vale."""
    fecha = str(f.get("fecha", "")).strip()
    try:
        d = date.fromisoformat(fecha)
    except ValueError:
        raise ErrorT("err.fecha") from None
    if d > date.today() + timedelta(days=366):
        raise ErrorT("err.fecha_futuro")
    id_ = id_bascula(f.get("bascula"))
    cat = basculas.catalogo()["claves"]
    med = dict(previa or {})
    med["fecha"] = fecha
    med["bascula"] = id_
    med["origen"] = origen_de(f.get("origen"), origen_de((previa or {}).get("origen")))
    rangos, pct = dict(med.get("rangos") or {}), dict(med.get("pct") or {})
    for _grupo, filas in campos_de(template_de_id(id_)):
        for c in filas:
            k = c["clave"]
            nombre = "@ib.c." + k
            n = _numero(f, k, k)
            lo, hi, p = (_numero(f, f"{k}_min", k), _numero(f, f"{k}_max", k), _numero(f, f"{k}_pct", k))
            if n is None:
                if c["obligatorio"]:
                    raise ErrorT("err.obligatorio", nombre=nombre)
                med.pop(k, None)
                rangos.pop(k, None)
                pct.pop(k, None)
                continue
            a, b = cat[k]["rango"]
            if not a <= n <= b:
                raise ErrorT("err.rango", nombre=nombre, lo=a, hi=b)
            med[k] = _limpio(n)
            if (lo is None) != (hi is None):
                raise ErrorT("err.rango_par", nombre=nombre)
            if lo is None:
                rangos.pop(k, None)
            else:
                if lo > hi:
                    raise ErrorT("err.minmax", nombre=nombre)
                rangos[k] = [_limpio(lo), _limpio(hi)]
            if p is None:
                pct.pop(k, None)
            elif p <= 0:
                raise ErrorT("err.pct", nombre=nombre)
            else:
                pct[k] = _limpio(p)
    if med.get("masa_grasa_kg") is None and med.get("peso_kg") is not None and med.get("pgc") is not None:
        med["masa_grasa_kg"] = round(med["peso_kg"] * med["pgc"] / 100, 1)   # se calcula si falta
    # % exacto de peso y masa grasa cuando la hoja trae su rango personal pero no el % (no se marca estimado)
    escalas = dict(med.get("escalas") or {})
    for k in cat:
        if f"escala_{k}" in f:   # lo que leyó la IA va oculto en el formulario; una regla rara se descarta
            esc = _escala(f.get(f"escala_{k}"))
            if esc:
                escalas[k] = esc
            else:
                escalas.pop(k, None)
    if escalas:
        med["escalas"] = escalas
    else:
        med.pop("escalas", None)
    escritos = set(pct)
    pct.update(pct_de_barras({**med, "rangos": rangos, "pct": pct}, template_de_id(id_)))
    if "estimados" in f:   # el formulario lo manda oculto (lo que leyó la IA); solo claves que siguen con %
        med["estimados"] = list(dict.fromkeys(k for k in str(f.get("estimados") or "").split(",") if k in escritos))
    for nombre, valor in (("rangos", rangos), ("pct", pct), ("estimados", med.get("estimados"))):
        if valor:
            med[nombre] = valor
        else:
            med.pop(nombre, None)
    hora = str(f.get("hora", "")).strip()
    if hora:
        med["hora"] = hora[:5]
    else:
        med.pop("hora", None)
    return med


def leido_a_valores(campos: dict) -> dict:
    """Lo que devolvió la lectura (claves del catálogo, fecha, hora, bascula, origen, rangos, pct), plano para el formulario.
    Lo que no es del catálogo se descarta."""
    cat = basculas.catalogo()["claves"]
    med = {k: v for k, v in campos.items() if k in cat or k in ("fecha", "hora")}
    for nombre in ("rangos", "pct"):
        d = campos.get(nombre)
        if isinstance(d, dict):
            med[nombre] = {k: v for k, v in d.items() if k in cat}
    if isinstance(campos.get("estimados"), list):
        med["estimados"] = [k for k in campos["estimados"] if k in (med.get("pct") or {})]
    if isinstance(campos.get("escalas"), dict):
        med["escalas"] = {k: v for k, v in campos["escalas"].items() if k in cat and isinstance(v, (list, tuple))}
    return valores_form(med)


def datos_guardados(med: dict) -> dict:
    """La tabla de «Datos guardados»: {bascula, n, m, filas [{clave, grupo, valor, rango, pct}], faltan [..], fuera [{clave, valor}]}."""
    tpl = template_de_id(med.get("bascula"))
    rangos, pct = med.get("rangos") or {}, med.get("pct") or {}
    filas, faltan, en_template = [], [], set()
    for grupo, campos in campos_de(tpl):
        for c in campos:
            k = c["clave"]
            en_template.add(k)
            v = med.get(k)
            fila = {"clave": k, "grupo": grupo, "unidad": c["unidad"], "valor": v, "pct": pct.get(k)}
            par = rangos.get(k)
            fila["rango"] = f"{par[0]} – {par[1]}" if isinstance(par, (list, tuple)) and len(par) == 2 else None
            (filas if isinstance(v, (int, float)) and not isinstance(v, bool) else faltan).append(fila)
    fuera = [{"clave": k, "valor": v} for k, v in med.items()
             if k not in META and k not in en_template and isinstance(v, (int, float)) and not isinstance(v, bool)]
    return {"bascula": med.get("bascula") or GENERICA, "n": len(filas), "m": len(filas) + len(faltan), "filas": filas, "faltan": faltan,
            "fuera": fuera, "origen": origen_de(med.get("origen"))}


def tarjeta_de_template(tpl: dict) -> dict:
    """Todo lo que muestra «Básculas que leemos» de un template."""
    cat = basculas.catalogo()["claves"]
    campos = [{"clave": c["clave"], "unidad": (cat.get(c["clave"]) or {}).get("unidad", ""),
               "rango_valido": (cat.get(c["clave"]) or {}).get("rango"), "rango": bool(c.get("rango")), "pct": bool(c.get("pct")),
               "grupo": c.get("grupo") or "nucleo"} for c in sorted(tpl.get("campos", []), key=lambda c: c.get("orden", 0))]
    fijas = [f for g in tpl.get("grupos", []) if g.get("tipo") == "barras" for f in g.get("filas", [])]
    rec = tpl.get("reconocer") or {}
    return {"id": tpl["id"], "nombre": tpl["nombre"], "modelos": rec.get("modelo") or [], "encabezados": rec.get("encabezados") or [],
            "unidades": tpl.get("unidades") or {}, "campos": campos, "barras": fijas}
