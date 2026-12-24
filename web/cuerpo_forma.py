"""Medición InBody (lógica pura, sin I/O): los campos del formulario, la medición en forma única a partir de lo escrito, la
regla de origen y la tabla de «Datos guardados». El catálogo y el acomodo único están en `dashboard/basculas/`."""
from datetime import date

from dashboard import basculas
from dashboard.basculas.forma import con_pct_de_barras

from . import inbody_fecha
from .errores import ErrorT

OBLIGATORIOS = ("peso_kg", "pgc", "mme_kg")
ORIGENES = ("manual", "foto", "csv")   # de peor a mejor: csv > foto > manual
EJEMPLOS = ("peso_kg", "pgc", "mme_kg", "masa_grasa_kg", "grasa_visceral", "puntuacion", "agua_l", "tmb_kcal", "altura_cm", "imc")
META = ("fecha", "hora", "nota", "bascula", "origen", "rangos", "pct", "estimados", "escalas")
NUCLEO = "nucleo"
SUGERIDAS = ("InBody 120", "InBody 270", "InBody 570", "InBody 770")


def origen_de(v, defecto="manual") -> str:
    return v if v in ORIGENES else defecto


def rango_origen(o) -> int:
    return ORIGENES.index(o) if o in ORIGENES else 0


def campos() -> list[tuple[str, list[dict]]]:
    """[(grupo, [campo])] en el orden del acomodo; campo = {clave, rango, pct, obligatorio, unidad, ejemplo}."""
    cat = basculas.catalogo()["claves"]
    grupos: dict[str, list[dict]] = {}
    for c in basculas.acomodo()["campos"]:
        grupos.setdefault(c["grupo"], []).append({
            "clave": c["clave"], "rango": bool(c.get("rango")), "pct": bool(c.get("pct")), "obligatorio": c["clave"] in OBLIGATORIOS,
            "unidad": (cat.get(c["clave"]) or {}).get("unidad", ""), "ejemplo": c["clave"] in EJEMPLOS})
    return list(grupos.items())


def sugerencias(meds: list[dict]) -> list[str]:
    """Las básculas que se sugieren al escribir: las que la persona ya usó (la más reciente primero) y las InBody comunes."""
    usadas = [basculas.etiqueta(m.get("bascula")) for m in sorted(meds, key=lambda m: str(m.get("fecha", "")), reverse=True)]
    unicas: dict[str, str] = {}
    for e in [*usadas, *SUGERIDAS]:
        if e:
            unicas.setdefault("".join(e.split()).casefold(), e)
    return list(unicas.values())


def hay_mas(med: dict) -> bool:
    """«Más datos» entra abierto si algo de lo que guarda (hora, otros datos, mínimos, máximos y %) ya trae valor; así
    también queda abierto con un error dentro (el formulario regresa lo escrito)."""
    nombres = ["hora"]
    for _grupo, filas in campos():
        for c in filas:
            nombres += [f"{c['clave']}{s}" for s in ("_min", "_max", "_pct")] + ([] if c["obligatorio"] else [c["clave"]])
    return any(str(med.get(n, "") if med.get(n) is not None else "").strip() for n in nombres)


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


def datos_de(plano: dict) -> dict:
    """Los datos de una medición plana (`valores_form`) para contarlos: {(tipo, clave): valor}; tipo v = valor, r = rango
    (mín y máx juntos), p = %."""
    cat = basculas.catalogo()["claves"]

    def n(x):
        try:
            return float(str(x).replace(",", "."))
        except ValueError:
            return str(x)
    out = {}
    for k, v in plano.items():
        if v is None or v == "":
            continue
        if k in cat:
            out["v", k] = n(v)
        elif k.endswith("_min") and k[:-4] in cat:
            out["r", k[:-4]] = (n(v), n(plano.get(f"{k[:-4]}_max", "")))
        elif k.endswith("_pct") and k[:-4] in cat:
            out["p", k[:-4]] = n(v)
    return out


def resumen_lectura(leido: dict, previo: dict | None, despues: dict) -> dict:
    """Cuentas de una hoja leída: {leidos, antes, despues, nuevos, cambian: [(tipo, clave)]}; `antes` es None sin medición previa."""
    nuevo = datos_de(despues)
    if previo is None:
        return {"leidos": len(datos_de(leido)), "antes": None, "despues": len(nuevo), "nuevos": len(nuevo), "cambian": []}
    viejo = datos_de(previo)
    return {"leidos": len(datos_de(leido)), "antes": len(viejo), "despues": len(nuevo),
            "nuevos": len(nuevo.keys() - viejo.keys()), "cambian": [k for k in nuevo if k in viejo and viejo[k] != nuevo[k]]}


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


def medicion_desde_form(f, previa: dict | None = None, exige_bascula: bool = False) -> dict:
    """Medición nueva en forma única = la previa (conserva lo que el formulario no maneja) + lo escrito; `bascula` es la
    etiqueta escrita (vacía = sin báscula; con `exige_bascula`, como en el formulario, es un error). Truena con `ErrorT`
    (clave i18n) si algo no vale."""
    fecha = str(f.get("fecha", "")).strip()
    try:
        d = date.fromisoformat(fecha)
    except ValueError:
        raise ErrorT("err.fecha") from None
    if inbody_fecha.es_futura(d):
        raise ErrorT("err.fecha_futuro")
    cat = basculas.catalogo()["claves"]
    med = dict(previa or {})
    med["fecha"] = fecha
    etiqueta = basculas.etiqueta(f.get("bascula") if "bascula" in f else med.get("bascula"))
    if etiqueta:
        med["bascula"] = etiqueta
    elif exige_bascula:
        raise ErrorT("err.obligatorio", nombre="@cform.bascula")
    else:
        med.pop("bascula", None)
    med["origen"] = origen_de(f.get("origen"), origen_de((previa or {}).get("origen")))
    rangos, pct = dict(med.get("rangos") or {}), dict(med.get("pct") or {})
    for _grupo, filas in campos():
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
                if f"{k}_min" in f or f"{k}_max" in f:   # un rango que el formulario no pintó se conserva
                    rangos.pop(k, None)
            else:
                if lo > hi:
                    raise ErrorT("err.minmax", nombre=nombre)
                rangos[k] = [_limpio(lo), _limpio(hi)]
            if p is None:
                if f"{k}_pct" in f:
                    pct.pop(k, None)
            elif p <= 0:
                raise ErrorT("err.pct", nombre=nombre)
            else:
                pct[k] = _limpio(p)
    if med.get("masa_grasa_kg") is None and med.get("peso_kg") is not None and med.get("pgc") is not None:
        med["masa_grasa_kg"] = round(med["peso_kg"] * med["pgc"] / 100, 1)   # se calcula si falta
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
    if "estimados" in f:   # el formulario lo manda oculto (lo que leyó la IA); solo claves que siguen con %
        med["estimados"] = list(dict.fromkeys(k for k in str(f.get("estimados") or "").split(",") if k in pct))
    # % exacto de las barras en kg cuando la medición trae su rango personal (reemplaza un estimado; no pisa uno escrito)
    exacta = con_pct_de_barras({**med, "rangos": rangos, "pct": pct})
    pct = exacta["pct"]
    if "estimados" in exacta:
        med["estimados"] = exacta["estimados"]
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


def leido_a_valores(leido: dict) -> dict:
    """Lo que devolvió la lectura (claves del catálogo, fecha, hora, bascula, origen, rangos, pct), plano para el formulario.
    Lo que no es del catálogo se descarta."""
    cat = basculas.catalogo()["claves"]
    med = {k: v for k, v in leido.items() if k in cat or k in ("fecha", "hora")}
    etiqueta = basculas.etiqueta(leido.get("bascula"))
    if etiqueta:
        med["bascula"] = etiqueta
    for nombre in ("rangos", "pct"):
        d = leido.get(nombre)
        if isinstance(d, dict):
            med[nombre] = {k: v for k, v in d.items() if k in cat}
    if isinstance(leido.get("estimados"), list):
        med["estimados"] = [k for k in leido["estimados"] if k in (med.get("pct") or {})]
    if isinstance(leido.get("escalas"), dict):
        med["escalas"] = {k: v for k, v in leido["escalas"].items() if k in cat and isinstance(v, (list, tuple))}
    return valores_form(med)


def datos_guardados(med: dict) -> dict:
    """La tabla de «Datos guardados»: {bascula (etiqueta o ""), n, m, filas [{clave, grupo, valor, rango, pct}], faltan [..],
    fuera [{clave, valor}]}. De lo que falta solo se lista lo principal."""
    rangos, pct = med.get("rangos") or {}, med.get("pct") or {}
    filas, faltan, conocidas = [], [], set()
    for grupo, del_grupo in campos():
        for c in del_grupo:
            k = c["clave"]
            conocidas.add(k)
            v = med.get(k)
            fila = {"clave": k, "grupo": grupo, "unidad": c["unidad"], "valor": v, "pct": pct.get(k)}
            par = rangos.get(k)
            fila["rango"] = f"{par[0]} – {par[1]}" if isinstance(par, (list, tuple)) and len(par) == 2 else None
            if isinstance(v, (int, float)) and not isinstance(v, bool):
                filas.append(fila)
            elif grupo == NUCLEO:
                faltan.append(fila)
    fuera = [{"clave": k, "valor": v} for k, v in med.items()
             if k not in META and k not in conocidas and isinstance(v, (int, float)) and not isinstance(v, bool)]
    return {"bascula": med.get("bascula") or "", "n": len(filas), "m": len(filas) + len(faltan), "filas": filas, "faltan": faltan,
            "fuera": fuera, "origen": origen_de(med.get("origen"))}


def agregar(guardadas: list[dict], med: dict) -> list[dict]:
    """`guardadas` con `med` puesta, por fecha: reemplaza la de su misma fecha y la «gemela» (mismos valores, día y año
    cruzados: la misma medición guardada dos veces); queda con la fecha de `med` y el mejor origen de las que se juntan."""
    gemelas = [m for m in guardadas if m["fecha"] == med["fecha"] or inbody_fecha.es_gemela(m, med)]
    mejor = max([med.get("origen"), *(m.get("origen") for m in gemelas)], key=lambda o: rango_origen(origen_de(o)))
    nueva = {**med, "origen": origen_de(mejor)}
    return sorted([m for m in guardadas if m not in gemelas] + [nueva], key=lambda m: m["fecha"])
