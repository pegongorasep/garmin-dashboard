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
    return (f"Esta es una hoja de resultados de InBody ({tpl['nombre']}).\n{tpl.get('contexto_haiku', '').strip()}\n\n"
            f"Campos (clave y unidad):\n{campos}\n\n"
            "Responde SOLO un objeto JSON, sin texto extra: las claves de arriba con su número (punto decimal, en la unidad "
            "indicada), `rangos` {clave: [min, max]} con los rangos impresos, `pct` {clave: número} con los porcentajes, "
            "`estimados` [claves de `pct` que estimaste y no estaban impresos], `fecha` (AAAA-MM-DD) y `hora` (HH:MM). "
            "Pon null o deja fuera lo que no se vea con claridad. No inventes nada.")


def _numero(v) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        return None
    try:
        n = float(str(v).replace(",", "."))
    except ValueError:
        return None
    return n if n == n and abs(n) != float("inf") else None


def _validar(crudo) -> dict:
    """Solo lo que el catálogo acepta: valores dentro de su rango válido; `rangos` con min <= max dentro del rango válido;
    `pct` > 0; `estimados` solo de claves con `pct`; fecha y hora con forma válida. Lo raro se descarta."""
    if not isinstance(crudo, dict):
        return {}
    cat = basculas.catalogo()["claves"]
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
    `estimados`, fecha, hora y `bascula` (id del template; `no_reconocida` si el modelo impreso es otro; `generica` si la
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
        texto = _preguntar(c, llave, bloque, _prompt(tpl), 2000, max(PRIMERA_S, TOTAL_S - (time.monotonic() - inicio)))
        leido = _validar(_json_de(texto or ""))
        if not leido:
            return {}
        extra = {"modelo_leido": _modelo_impreso(primera)} if bascula == NO_RECONOCIDA else {}
        return {**leido, "bascula": bascula, **extra}
    except Exception:
        return {}
    finally:
        if cliente is None:
            c.close()
