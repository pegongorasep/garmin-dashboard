"""Lectura de la hoja de InBody (foto o PDF sin texto) con Claude Haiku, por HTTP con httpx (sin SDK).

`leer_imagen` nunca lanza (devuelve {} si falla o no hay llave) y nunca registra el contenido ni lo leído.
Hace dos llamadas de red (la báscula y la hoja; hasta 45 s en total): quien la llame debe hacer `db.commit()` ANTES (suelta la conexión; regla de AGENTS.md)
y después `registrar_lectura` + commit. El tope mensual (`LECTURAS_HAIKU_MES`) lo revisa quien llama con `lecturas_del_mes`.
"""
import base64
import json
import re
import time
from datetime import date, datetime

import httpx
import sqlalchemy as sa
from sqlalchemy.orm import Session

from dashboard import basculas
from dashboard.basculas import GENERICA, NO_RECONOCIDA
from web.modelos import LecturaInbody, ahora

LECTURAS_HAIKU_MES = 10
MODELO = "claude-haiku-5-5"
URL = "https://api.anthropic.com/v1/messages"
TIPOS = {"png": "image/png", "jpeg": "image/jpeg", "webp": "image/webp"}
PRIMERA_S, TOTAL_S = 10, 45   # espera de la primera pasada y de las dos juntas (segundos)
LB_A_KG, IN_A_CM = 0.45359237, 2.54
MAX_HISTORIAL = 8


def lecturas_del_mes(db: Session, usuario_id: int) -> int:
    """Lecturas con Haiku de la persona en el mes calendario en curso (UTC)."""
    hoy = ahora()
    inicio = datetime(hoy.year, hoy.month, 1)
    return db.scalar(sa.select(sa.func.count()).select_from(LecturaInbody)
                     .where(LecturaInbody.usuario_id == usuario_id, LecturaInbody.creada >= inicio)) or 0


def registrar_lectura(db: Session, usuario_id: int) -> None:
    db.add(LecturaInbody(usuario_id=usuario_id))
    db.flush()


def _prompt_modelo() -> str:
    ids = "; ".join(f"{i} ({t['nombre']})" for i, t in basculas.templates().items() if i != GENERICA)
    return ("Esta es una hoja de resultados de una báscula de bioimpedancia. Mira el modelo impreso en la hoja (texto, no el "
            f"diseño) y responde SOLO con uno de estos ids: {ids}; o {NO_RECONOCIDA} si el modelo impreso es otro o no se ve; en ese caso escribe {NO_RECONOCIDA}: y el modelo tal como está impreso (texto corto, solo el nombre del modelo).")


def _prompt(tpl: dict) -> str:
    """Segunda pasada: claves del catálogo con unidad, lo que trae el template y el formato de la respuesta."""
    cat = basculas.catalogo()["claves"]
    campos = "\n".join(f"- {c['clave']} ({(cat.get(c['clave']) or {}).get('unidad') or 'sin unidad'})"
                       f"{'; con rango impreso' if c.get('rango') else ''}{'; con % impreso' if c.get('pct') else ''}"
                       for c in sorted(tpl.get("campos", []), key=lambda c: c.get("orden", 0)))
    sin_rango = [c["clave"] for c in tpl.get("campos", []) if c.get("pct") and not c.get("rango")]
    if tpl.get("pct_barras") == "estimar":
        pct = "El % de las barras no está impreso: estima el de cada barra con % (" + ", ".join(sin_rango) + "). "
    elif sin_rango:   # calcular_de_rangos: el resto lo calcula el sistema desde el rango impreso; no lo estimes
        pct = "Estima el % de la barra solo de " + ", ".join(sin_rango) + " (las demás NO llevan pct). "
    else:
        pct = ""
    medida = [f["clave"] for g in tpl.get("grupos", []) if g.get("tipo") == "barras" for f in g["filas"] if f.get("escala_medida")]
    escalas = f"`escalas` {{clave: [los 11 números de la regla impresa]}} para {', '.join(medida)}, " if medida else ""
    historial = (f"`historial` (hasta {MAX_HISTORIAL} filas de la tabla de historial: {{fecha, hora, peso_kg, mme_kg, pgc, razon_ecw}}), "
                 if tpl.get("historial") else "")
    return (f"Esta es una hoja de resultados de InBody ({tpl['nombre']}).\n{tpl.get('contexto_haiku', '').strip()}\n\n"
            f"Campos (clave y unidad):\n{campos}\n\n"
            "Responde SOLO un objeto JSON, sin texto extra: las claves de arriba con su número (punto decimal, en la unidad "
            "indicada), `rangos` {clave: [min, max]} con los rangos impresos, `pct` {clave: número} con los porcentajes, "
            f"`estimados` [claves de `pct` que estimaste y no estaban impresos], {escalas}{historial}`fecha` (AAAA-MM-DD) y `hora` (HH:MM). "
            f"{pct}Pon null o deja fuera lo que no se vea con claridad. No inventes nada.")


def _numero(v) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        return None
    try:
        n = float(str(v).replace(",", "."))
    except ValueError:
        return None
    return n if n == n and abs(n) != float("inf") else None


def _a_metrico(crudo: dict, tpl: dict | None) -> dict:
    """Copia de lo leído con lb -> kg (y L del agua, que la hoja de EE. UU. imprime en lb) y pulgadas -> cm si el template es de
    una hoja en lb, salvo que la lectura diga `"unidad": "kg"`. Convierte valores y rangos; `pct` y razones no cambian."""
    if not isinstance(crudo, dict) or (tpl or {}).get("unidades", {}).get("peso") != "lb" or str(crudo.get("unidad", "")).lower() == "kg":
        return crudo
    cat = basculas.catalogo()["claves"]

    def conv(clave, v):
        n = _numero(v)
        if n is None or clave not in cat:
            return v
        if cat[clave]["unidad"] in ("kg", "L"):
            return round(n * LB_A_KG, 2)
        return round(n * IN_A_CM, 1) if clave == "altura_cm" else v
    out = {k: conv(k, v) if k in cat else v for k, v in crudo.items()}
    if isinstance(crudo.get("rangos"), dict):
        out["rangos"] = {k: [conv(k, x) for x in par] if isinstance(par, (list, tuple)) else par for k, par in crudo["rangos"].items()}
    return out


def _escalas(crudo, tpl: dict | None) -> tuple[dict, dict]:
    """({clave: regla}, {clave: [min, max]}) de las barras del template cuya regla se imprime distinta en cada hoja
    (`escala_medida`): regla creciente de 11 números; el rango normal es el que va entre los `normal_indices` de la regla."""
    esc, normal = {}, {}
    pedidas = crudo.get("escalas") if isinstance(crudo, dict) and isinstance(crudo.get("escalas"), dict) else {}
    for g in (tpl or {}).get("grupos", []):
        for f in g.get("filas", []) if g.get("tipo") == "barras" else ():
            r = pedidas.get(f["clave"]) if f.get("escala_medida") else None
            nums = [_numero(x) for x in r] if isinstance(r, (list, tuple)) else []
            if len(nums) == 11 and None not in nums and all(a < b for a, b in zip(nums, nums[1:])) and 0 <= nums[0] and nums[-1] <= 1000:
                nums = [int(x) if x == int(x) else x for x in nums]
                esc[f["clave"]] = nums
                i, j = f.get("normal_indices", [2, 4])
                normal[f["clave"]] = [nums[i], nums[j]]
    return esc, normal


def _historial(crudo, tpl: dict | None) -> list[dict]:
    """Las filas de la tabla de historial de la hoja (solo con `historial: true` en el template; máx. `MAX_HISTORIAL`): cada
    una con fecha válida y lo que el catálogo acepte (peso, músculo, % de grasa, razón AEC/ACT), ya en kg."""
    filas = crudo.get("historial") if isinstance(crudo, dict) else None
    if not (tpl or {}).get("historial") or not isinstance(filas, list):
        return []
    out = []
    for f in filas[:MAX_HISTORIAL]:
        if not isinstance(f, dict):
            continue
        v = _validar({**_a_metrico({**f, "unidad": crudo.get("unidad")}, tpl)}, None)
        if v.get("fecha"):
            out.append({k: x for k, x in v.items() if k in ("fecha", "hora", "peso_kg", "mme_kg", "pgc", "razon_ecw")})
    return out


def _validar(crudo, tpl: dict | None = None) -> dict:
    """Solo lo que el catálogo acepta: valores dentro de su rango válido; `rangos` con min <= max dentro del rango válido;
    `pct` > 0; `estimados` solo de claves con `pct`; fecha y hora con forma válida. Lo raro se descarta. Con `tpl`: convierte
    lb/in, valida `escalas` (y deriva `rangos` de la regla) y `historial`."""
    if not isinstance(crudo, dict):
        return {}
    cat = basculas.catalogo()["claves"]
    original = crudo
    crudo = _a_metrico(crudo, tpl)
    out: dict = {}
    for clave, d in cat.items():
        n = _numero(crudo.get(clave))
        if n is not None and d["rango"][0] <= n <= d["rango"][1]:
            out[clave] = round(n) if d.get("entero") else (int(n) if n == int(n) else n)
    rangos = {}
    for clave, par in (crudo.get("rangos") or {}).items() if isinstance(crudo.get("rangos"), dict) else ():
        if clave in cat and isinstance(par, (list, tuple)) and len(par) == 2:
            lo, hi = _numero(par[0]), _numero(par[1])
            a, b = cat[clave]["rango"]
            if lo is not None and hi is not None and lo <= hi and a <= lo and hi <= b:
                rangos[clave] = [int(x) if x == int(x) else x for x in (lo, hi)]
    pct = {}
    for clave, v in (crudo.get("pct") or {}).items() if isinstance(crudo.get("pct"), dict) else ():
        n = _numero(v)
        if clave in cat and n is not None and 0 < n <= 1000:
            pct[clave] = int(n) if n == int(n) else n
    est = [k for k in (crudo.get("estimados") if isinstance(crudo.get("estimados"), list) else []) if isinstance(k, str) and k in pct]
    for nombre, valor in (("rangos", rangos), ("pct", pct), ("estimados", list(dict.fromkeys(est)))):
        if valor:
            out[nombre] = valor
    if tpl:
        esc, normal = _escalas(original, tpl)
        if esc:
            out["escalas"] = esc
            out["rangos"] = {**out.get("rangos", {}), **normal}   # la franja normal sale de la regla de esta hoja
        hist = _historial(original, tpl)
        if hist:
            out["historial"] = hist
    f = crudo.get("fecha")
    if isinstance(f, str):
        try:
            out["fecha"] = date.fromisoformat(f.strip()).isoformat()
        except ValueError:
            pass
    h = crudo.get("hora")
    if isinstance(h, str) and (m := re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", h.strip())):
        out["hora"] = f"{int(m[1]):02d}:{m[2]}"
    return out


def _json_de(texto: str):
    try:
        return json.loads(texto)
    except ValueError:
        pass
    a, b = texto.find("{"), texto.rfind("}")
    if a >= 0 and b > a:
        try:
            return json.loads(texto[a:b + 1])
        except ValueError:
            return None
    return None


def _bloque(datos: bytes, tipo: str) -> dict:
    return {"type": "document" if tipo == "pdf" else "image",
            "source": {"type": "base64", "media_type": "application/pdf" if tipo == "pdf" else TIPOS[tipo],
                       "data": base64.b64encode(datos).decode()}}


def _preguntar(c, llave: str, bloque: dict, texto: str, max_tokens: int, timeout: float) -> str | None:
    cuerpo = {"model": MODELO, "max_tokens": max_tokens,
              "messages": [{"role": "user", "content": [bloque, {"type": "text", "text": texto}]}]}
    cabeceras = {"x-api-key": llave, "anthropic-version": "2023-06-01", "content-type": "application/json"}
    r = c.post(URL, json=cuerpo, headers=cabeceras, timeout=timeout)
    if r.status_code != 200:
        return None
    return "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text")


def _modelo_de(texto: str | None) -> str:
    """Id de template de la respuesta de la primera pasada; `no_reconocida` si dice que es otro; sin respuesta útil, genérica."""
    t = (texto or "").strip().lower()
    if NO_RECONOCIDA in t:
        return NO_RECONOCIDA
    for i in basculas.templates():
        if i != GENERICA and re.search(rf"(?<![a-z0-9]){re.escape(str(i).lower())}(?![a-z0-9])", t):
            return str(i)
    return GENERICA


def _modelo_impreso(texto: str | None) -> str:
    """El modelo que escribió la primera pasada tras `no_reconocida:` (≤80, una línea); '' si no lo dio."""
    m = re.search(rf"{NO_RECONOCIDA}\W*[:\-]\s*(.+)", texto or "", re.I)
    return re.sub(r"[\x00-\x1f\x7f`\"*]+", " ", m[1]).strip()[:80] if m else ""


def leer_imagen(settings, datos: bytes, tipo: str, cliente=None) -> dict:
    """`tipo` = 'png' | 'jpeg' | 'webp' | 'pdf' (de `inbody_lectura.detectar_tipo`). Dos pasadas = una lectura: 1) qué báscula
    es (corta); 2) la hoja con el contexto de su template (`contexto_haiku`). Devuelve claves del catálogo, `rangos`, `pct`,
    `estimados`, `escalas`, `historial` (solo con template que lo pide), fecha, hora y `bascula` (id del template; `no_reconocida` si el modelo impreso es otro; `generica` si la
    primera pasada falla). `cliente`: un `httpx.Client` (en pruebas, con MockTransport). {} si no hay llave, el tipo no sirve
    o la segunda pasada falla."""
    llave = getattr(settings, "anthropic_api_key", "")
    if not llave or not datos or (tipo != "pdf" and tipo not in TIPOS):
        return {}
    c = cliente or httpx.Client()
    try:
        inicio = time.monotonic()
        bloque = _bloque(datos, tipo)
        try:
            primera = _preguntar(c, llave, bloque, _prompt_modelo(), 100, PRIMERA_S)
            bascula = _modelo_de(primera)
        except Exception:
            primera, bascula = None, GENERICA
        tpl = basculas.template(bascula) or basculas.templates()[GENERICA]
        texto = _preguntar(c, llave, bloque, _prompt(tpl), 3000 if tpl.get("historial") else 2000, max(PRIMERA_S, TOTAL_S - (time.monotonic() - inicio)))
        leido = _validar(_json_de(texto or ""), tpl)
        if not leido:
            return {}
        extra = {"modelo_leido": _modelo_impreso(primera)} if bascula == NO_RECONOCIDA else {}
        return {**leido, "bascula": bascula, **extra}
    except Exception:
        return {}
    finally:
        if cliente is None:
            c.close()
