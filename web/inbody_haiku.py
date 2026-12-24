"""Lectura de la hoja de InBody (foto o PDF sin texto) con Claude Haiku, por HTTP con httpx (sin SDK).

`leer_imagen` nunca lanza (devuelve {} si no pudo leer o no hay llave, {"_fallo": True} si el servicio no respondió) y nunca registra el contenido ni lo leído.
Hace una sola llamada de red (hasta 45 s; cuenta como una lectura): quien la llame debe hacer `db.commit()` ANTES (suelta la conexión; regla de AGENTS.md)
y después `registrar_lectura` + commit. El tope mensual (`LECTURAS_HAIKU_MES`) lo revisa quien llama con `lecturas_del_mes`.
"""
import base64
import json
import re
from datetime import datetime, timedelta

import httpx
import sqlalchemy as sa
from sqlalchemy.orm import Session

from dashboard import basculas
from dashboard.basculas.forma import BARRAS_KG, con_pct_de_barras
from web import inbody_fecha
from web.modelos import LecturaInbody, ahora

LECTURAS_HAIKU_MES = 10
LECTURAS_HAIKU_DIA_GLOBAL = 200   # readings by all accounts together in 24 h
MODELO = "claude-haiku-5-5"
URL = "https://api.anthropic.com/v1/messages"
TIPOS = {"png": "image/png", "jpeg": "image/jpeg", "webp": "image/webp"}
ESPERA_S, MAX_TOKENS = 45, 8000
LB_A_KG, IN_A_CM = 0.45359237, 2.54
MAX_HISTORIAL = 8
MAX_DESCONOCIDOS = 20


def lecturas_del_mes(db: Session, usuario_id: int) -> int:
    """Lecturas con Haiku de la persona en el mes calendario en curso (UTC)."""
    hoy = ahora()
    inicio = datetime(hoy.year, hoy.month, 1)
    return db.scalar(sa.select(sa.func.count()).select_from(LecturaInbody)
                     .where(LecturaInbody.usuario_id == usuario_id, LecturaInbody.creada >= inicio)) or 0


def lecturas_del_dia(db: Session) -> int:
    """Readings by everyone in the last 24 h (sign-up is open: the per-person cap alone does not bound the bill)."""
    return db.scalar(sa.select(sa.func.count()).select_from(LecturaInbody)
                     .where(LecturaInbody.creada >= ahora() - timedelta(hours=24))) or 0


def registrar_lectura(db: Session, usuario_id: int) -> LecturaInbody:
    lectura = LecturaInbody(usuario_id=usuario_id)
    db.add(lectura)
    db.flush()
    return lectura


def _campo(clave: str, d: dict, en_acomodo: dict) -> str:
    """Un renglón del catálogo para las instrucciones: clave, unidad, cómo viene impreso (en y es) y si suele traer rango o %."""
    etiquetas = d.get("etiquetas") or {}
    nombres = "; ".join(f"{i}: " + " / ".join(dict.fromkeys(re.sub(r"\([^()]*\)\s*$", "", e).strip() for e in etiquetas[i]))
                        for i in ("en", "es") if etiquetas.get(i))
    c = en_acomodo.get(clave) or {}
    return (f"- {clave} ({d.get('unidad') or 'sin unidad'}) [{nombres}]"
            f"{'; puede traer rango' if c.get('rango') else ''}{'; puede traer %' if c.get('pct') else ''}")


def _prompt() -> str:
    """Las instrucciones de la única pasada: el contexto del acomodo, todo el catálogo (etiquetas y unidades) y el formato."""
    acomodo = basculas.acomodo()
    en_acomodo = {c["clave"]: c for c in acomodo["campos"]}
    campos = "\n".join(_campo(k, d, en_acomodo) for k, d in basculas.catalogo()["claves"].items())
    reglas = "; ".join(f"{k}: {', '.join(str(x) for x in basculas.barras()[k]['escala'])}" for k in BARRAS_KG)
    return (f"{acomodo['contexto_haiku'].strip()}\n\nCampos (clave, unidad y cómo viene impreso):\n{campos}\n\n"
            "Responde SOLO un objeto JSON, sin texto extra: las claves de arriba con su número (punto decimal), `modelo`, `unidad` "
            "(\"kg\" o \"lb\"), `altura_ft` y `altura_in` (solo en pies y pulgadas), `rangos` {clave: [min, max]} con los rangos "
            "impresos, `pct` {clave: número} con los porcentajes, `estimados` [claves de `pct` que estimaste y no estaban "
            "impresos], `escalas` {\"pgc\": [los 11 números de la regla impresa]}, "
            f"`historial` (hasta {MAX_HISTORIAL} filas), `desconocidos` (hasta {MAX_DESCONOCIDOS} nombres), `fecha` (AAAA-MM-DD) "
            "y `hora` (HH:MM). Las fechas de InBody se imprimen con el AÑO PRIMERO (aa.mm.dd o aaaa.mm.dd): «24.05.25» es el 25 de mayo de 2024, "
            "nunca el 24 de mayo de 2025; nunca pongas una fecha futura. "
            "Barras de peso_kg, mme_kg y masa_grasa_kg: si la hoja imprime el rango (mín–máx) junto al valor, léelo en `rangos` y NO "
            "pongas su `pct`; si no, SIEMPRE estima el % de la barra y ponlo en `pct`, con la clave en `estimados`. Estimar esas "
            "barras sí se pide y no cuenta como inventar. Cómo: mira dónde termina la barra, ubica ese punto entre los dos números "
            "de la regla impresa encima que lo rodean e interpola (a media distancia entre 100 y 110 es 105). El resultado es el "
            f"% de la regla, no los kg. Reglas habituales de InBody, de izquierda a derecha ({reglas}); si la hoja imprime otra, "
            "usa la de la hoja. "
            "Solo en hojas InBody se estiman barras. "
            "Antes de responder revisa que en una hoja InBody no te falte nada de esto: el % de cada segmento impreso (en "
            "`pct`), la barra de mme_kg (su rango o su % estimado) y `escalas.pgc` si se ve la regla del % de grasa. "
            "Pon null o deja fuera lo que no se vea con claridad. No inventes nada.")


def _numero(v) -> float | None:
    if isinstance(v, bool) or not isinstance(v, (int, float, str)):
        return None
    try:
        n = float(str(v).replace(",", "."))
    except ValueError:
        return None
    return n if n == n and abs(n) != float("inf") else None


def _a_metrico(crudo: dict) -> dict:
    """Copia de lo leído con lb -> kg (y L del agua, que la hoja en lb imprime en lb) y pies/pulgadas -> cm, solo si la lectura
    dice `"unidad": "lb"` (la estatura en `altura_ft`/`altura_in` se convierte siempre). Convierte valores y rangos; `pct` y
    razones no cambian."""
    ft, pulg = _numero(crudo.get("altura_ft")), _numero(crudo.get("altura_in"))
    en_lb = str(crudo.get("unidad", "")).lower() == "lb"
    cat = basculas.catalogo()["claves"]

    def conv(clave, v):
        n = _numero(v)
        if not en_lb or n is None or clave not in cat:
            return v
        if cat[clave]["unidad"] in ("kg", "L"):
            return round(n * LB_A_KG, 2)
        return round(n * IN_A_CM, 1) if cat[clave]["unidad"] == "cm" else v
    out = {k: conv(k, v) for k, v in crudo.items()}
    if ft is not None:
        out["altura_cm"] = round((ft * 12 + (pulg or 0)) * IN_A_CM, 1)
    if isinstance(crudo.get("rangos"), dict):
        out["rangos"] = {k: [conv(k, x) for x in par] if isinstance(par, (list, tuple)) else par for k, par in crudo["rangos"].items()}
    return out


def _escalas(crudo) -> tuple[dict, dict]:
    """({clave: regla}, {clave: [min, max]}) de las barras cuya regla se imprime distinta en cada hoja (`escala_medida`): regla
    creciente de 11 números; el rango normal es el que va entre los `normal_indices` de la regla."""
    esc, normal = {}, {}
    pedidas = crudo.get("escalas") if isinstance(crudo, dict) and isinstance(crudo.get("escalas"), dict) else {}
    for clave, f in basculas.barras().items():
        r = pedidas.get(clave) if f.get("escala_medida") else None
        nums = [_numero(x) for x in r] if isinstance(r, (list, tuple)) else []
        if len(nums) == 11 and None not in nums and all(a < b for a, b in zip(nums, nums[1:])) and 0 <= nums[0] and nums[-1] <= 1000:
            nums = [int(x) if x == int(x) else x for x in nums]
            esc[clave] = nums
            i, j = f.get("normal_indices", [2, 4])
            normal[clave] = [nums[i], nums[j]]
    return esc, normal


def _historial(crudo) -> list[dict]:
    """Las filas de la tabla de historial de la hoja (máx. `MAX_HISTORIAL`): cada
    una con fecha válida y lo que el catálogo acepte (peso, músculo, % de grasa, razón AEC/ACT), ya en kg."""
    filas = crudo.get("historial") if isinstance(crudo, dict) else None
    if not isinstance(filas, list):
        return []
    out = []
    for f in filas[:MAX_HISTORIAL]:
        if not isinstance(f, dict):
            continue
        v = _validar({**f, "unidad": crudo.get("unidad")}, fila=True)
        if v.get("fecha"):
            out.append({k: x for k, x in v.items() if k in ("fecha", "hora", "peso_kg", "mme_kg", "pgc", "razon_ecw")})
    return out


def _validar(crudo, fila: bool = False) -> dict:
    """Solo lo que el catálogo acepta: valores dentro de su rango válido; `rangos` con min <= max dentro del rango válido;
    `pct` > 0; `estimados` solo de claves con `pct`; fecha y hora con forma válida. Lo raro se descarta. Convierte lb y ft/in.
    Salvo en una `fila` del historial: `modelo` -> `bascula` (etiqueta), `desconocidos` (solo nombres), `escalas` (y los
    `rangos` que salen de la regla), `historial` y el % exacto de las barras cuya hoja trae rango. Otra marca: solo valores
    (ni regla ni % estimados ni calculados)."""
    if not isinstance(crudo, dict):
        return {}
    cat = basculas.catalogo()["claves"]
    original = crudo
    crudo = _a_metrico(crudo)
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
    bascula = None if fila else _modelo_de(original.get("modelo"))
    otra_marca = bool(bascula) and not basculas.es_inbody(bascula)
    if otra_marca:
        pct, est = {k: v for k, v in pct.items() if k not in est}, []
    for nombre, valor in (("rangos", rangos), ("pct", pct), ("estimados", list(dict.fromkeys(est)))):
        if valor:
            out[nombre] = valor
    if not fila:
        hist = _historial(original)
        if hist:
            out["historial"] = hist
        if not otra_marca:
            esc, normal = _escalas(original)
            if esc:
                out["escalas"] = esc
                out["rangos"] = {**normal, **out.get("rangos", {})}   # sin franja impresa, sale de la regla de esta hoja
            out = con_pct_de_barras(out)
            if not out.get("estimados"):
                out.pop("estimados", None)
        nuevos = basculas.nombres_desconocidos(original.get("desconocidos"), MAX_DESCONOCIDOS)
        if nuevos:
            out["desconocidos"] = nuevos
        if bascula and out:
            out["bascula"] = bascula
    f = crudo.get("fecha")
    if isinstance(f, str):
        fecha = inbody_fecha.iso_valida(f) or inbody_fecha.fecha_en_texto(f)   # AAAA-MM-DD; if the model copied «24.05.25», year first
        if fecha:
            out["fecha"] = fecha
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


BAD_FILE_STATUS = (400, 413)   # the file itself was refused; any other error is the service, and trying again may work


class ServiceDown(Exception):
    """The reading service did not answer (already logged)."""


def _preguntar(c, llave: str, bloque: dict) -> str | None:
    # Haiku 5.5 piensa por defecto y eso se come `max_tokens` (el JSON llegaba cortado): aquí solo se transcribe.
    cuerpo = {"model": MODELO, "max_tokens": MAX_TOKENS, "thinking": {"type": "disabled"},
              "messages": [{"role": "user", "content": [bloque, {"type": "text", "text": _prompt()}]}]}
    cabeceras = {"x-api-key": llave, "anthropic-version": "2023-06-01", "content-type": "application/json"}
    r = c.post(URL, json=cuerpo, headers=cabeceras, timeout=ESPERA_S)
    if r.status_code != 200:
        _anotar(status=r.status_code)
        if r.status_code in BAD_FILE_STATUS:
            return None
        raise ServiceDown()
    resp = r.json()
    texto = "".join(b.get("text", "") for b in resp.get("content", []) if b.get("type") == "text")
    uso = resp.get("usage") or {}
    leido = _json_de(texto)
    cuantos = {n: len(v) for n in ("rangos", "pct", "escalas") if isinstance(leido, dict) and isinstance(v := leido.get(n), dict)}
    _anotar(status=200, fin=resp.get("stop_reason"), tokens=uso.get("output_tokens"), json=leido is not None,
            claves=len(leido) if isinstance(leido, dict) else 0, **cuantos)
    return texto


def _anotar(**datos) -> None:
    """Un renglón técnico por lectura en Cloud Logging: estado, fin y cuentas; nunca la hoja, lo leído ni mensajes."""
    fin = datos.get("fin")
    if fin not in (None, "end_turn", "max_tokens", "refusal", "stop_sequence"):
        datos["fin"] = "otro"
    print(json.dumps({"severity": "INFO", "message": "inbody_haiku", "inbody": datos}), flush=True)


def _modelo_de(texto) -> str | None:
    """La etiqueta del modelo impreso; None si no vino o no es un nombre corto."""
    if not isinstance(texto, str):
        return None
    t = texto.strip().strip("`\"'*. ")
    if not t or "\n" in t or t.lower() in ("no_visible", "null", "none"):
        return None
    m = re.search(r"inbody[ .\-]*(\d{3}[a-z]?)(?![a-z0-9])", t, re.I)
    if m:
        return basculas.modelo_a_etiqueta(m[1])
    return basculas.modelo_a_etiqueta(t) if len(t) <= basculas.MAX_ETIQUETA else None


def leer_imagen(settings, datos: bytes, tipo: str, cliente=None) -> dict:
    """`tipo` = 'png' | 'jpeg' | 'webp' | 'pdf' (de `inbody_lectura.detectar_tipo`). Una sola pasada = una lectura. Devuelve
    claves del catálogo, `rangos`, `pct`, `estimados`, `escalas`, `historial`, `desconocidos` (nombres de datos que el catálogo
    no tiene), fecha, hora y `bascula` (etiqueta del modelo, solo si se ve). `cliente`: un `httpx.Client` (en pruebas, con
    MockTransport). {} si no hay llave, el tipo no sirve o no se pudo leer; {"_fallo": True} si el servicio no respondió."""
    llave = getattr(settings, "anthropic_api_key", "")
    if not llave or not datos or (tipo != "pdf" and tipo not in TIPOS):
        return {}
    c = cliente or httpx.Client()
    try:
        return _validar(_json_de(_preguntar(c, llave, _bloque(datos, tipo)) or ""))
    except ServiceDown:
        return {"_fallo": True}
    except httpx.HTTPError as ex:
        _anotar(error=type(ex).__name__)
        return {"_fallo": True}
    except Exception as ex:
        _anotar(error=type(ex).__name__)
        return {}
    finally:
        if cliente is None:
            c.close()
