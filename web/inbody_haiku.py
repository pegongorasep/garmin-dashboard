"""Lectura de la hoja de InBody (foto o PDF sin texto) con Claude Haiku, por HTTP con httpx (sin SDK).

`leer_imagen` nunca lanza (devuelve {} si falla o no hay llave) y nunca registra el contenido ni lo leído.
Hace una llamada de red de hasta 20 s: quien la llame debe hacer `db.commit()` ANTES (suelta la conexión; regla de AGENTS.md)
y después `registrar_lectura` + commit. El tope mensual (`LECTURAS_HAIKU_MES`) lo revisa quien llama con `lecturas_del_mes`.
"""
import base64
import json
import re
from datetime import date, datetime

import httpx
import sqlalchemy as sa
from sqlalchemy.orm import Session

from web.ajustes_web import TODOS_CAMPOS
from web.modelos import LecturaInbody, ahora

LECTURAS_HAIKU_MES = 10
MODELO = "claude-haiku-5-5"
URL = "https://api.anthropic.com/v1/messages"
TIPOS = {"png": "image/png", "jpeg": "image/jpeg", "webp": "image/webp"}
_ENTERAS = ("grasa_visceral", "puntuacion", "altura_cm", "tmb_kcal")


def lecturas_del_mes(db: Session, usuario_id: int) -> int:
    """Lecturas con Haiku de la persona en el mes calendario en curso (UTC)."""
    hoy = ahora()
    inicio = datetime(hoy.year, hoy.month, 1)
    return db.scalar(sa.select(sa.func.count()).select_from(LecturaInbody)
                     .where(LecturaInbody.usuario_id == usuario_id, LecturaInbody.creada >= inicio)) or 0


def registrar_lectura(db: Session, usuario_id: int) -> None:
    db.add(LecturaInbody(usuario_id=usuario_id))
    db.flush()


def _prompt() -> str:
    claves = ", ".join(c[0] for c in TODOS_CAMPOS)
    return ("Esta es una hoja de resultados de InBody. Responde SOLO un objeto JSON, sin texto extra, con estas claves: "
            f"{claves}, fecha (AAAA-MM-DD), hora (HH:MM). Los valores son números (kg, %, cm; punto decimal) y la fecha y hora "
            "como texto. Pon null en lo que no se vea con claridad. No inventes nada.")


def _validar(crudo) -> dict:
    """Solo valores numéricos dentro de los rangos de TODOS_CAMPOS, más fecha y hora con forma válida."""
    if not isinstance(crudo, dict):
        return {}
    out: dict = {}
    for clave, _n, _o, lo, hi in TODOS_CAMPOS:
        v = crudo.get(clave)
        if isinstance(v, bool) or not isinstance(v, (int, float, str)):
            continue
        try:
            n = float(str(v).replace(",", "."))
        except ValueError:
            continue
        if lo <= n <= hi:
            out[clave] = int(n) if clave in _ENTERAS and n == int(n) else n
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


def leer_imagen(settings, datos: bytes, tipo: str, cliente=None) -> dict:
    """`tipo` = 'png' | 'jpeg' | 'webp' | 'pdf' (de `inbody_lectura.detectar_tipo`). Mismas claves que `extraer_campos`.
    `cliente`: un `httpx.Client` (en pruebas, con MockTransport). {} si no hay llave, el tipo no sirve o algo falla."""
    llave = getattr(settings, "anthropic_api_key", "")
    if not llave or not datos or (tipo != "pdf" and tipo not in TIPOS):
        return {}
    try:
        if tipo == "pdf":
            bloque = {"type": "document", "source": {"type": "base64", "media_type": "application/pdf",
                                                      "data": base64.b64encode(datos).decode()}}
        else:
            bloque = {"type": "image", "source": {"type": "base64", "media_type": TIPOS[tipo],
                                                   "data": base64.b64encode(datos).decode()}}
        cuerpo = {"model": MODELO, "max_tokens": 400,
                  "messages": [{"role": "user", "content": [bloque, {"type": "text", "text": _prompt()}]}]}
        cabeceras = {"x-api-key": llave, "anthropic-version": "2023-06-01", "content-type": "application/json"}
        c = cliente or httpx.Client()
        try:
            r = c.post(URL, json=cuerpo, headers=cabeceras, timeout=20)
        finally:
            if cliente is None:
                c.close()
        if r.status_code != 200:
            return {}
        texto = "".join(b.get("text", "") for b in r.json().get("content", []) if b.get("type") == "text")
        return _validar(_json_de(texto))
    except Exception:
        return {}
