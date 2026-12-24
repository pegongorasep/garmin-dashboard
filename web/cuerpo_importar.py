"""Importar varias mediciones de InBody de golpe (G4): lógica pura. Del archivo salen las filas leídas (`inbody_lectura`);
aquí se validan con el catálogo, se clasifican contra lo guardado (nueva / reemplaza / se omite) y se firman para viajar
en el formulario de confirmar sin volver a subir el archivo."""
import hashlib
import hmac
import json
from datetime import date

from dashboard import basculas

from . import cuerpo_forma as cf
from .errores import ErrorT

MAX_FILAS = 500
NUEVA, REEMPLAZA, OMITE = "nueva", "reemplaza", "omite"


def fila_valida(fila) -> bool:
    return isinstance(fila, dict) and all(isinstance(fila.get(k), (int, float)) and not isinstance(fila.get(k), bool)
                                          for k in cf.OBLIGATORIOS)


def _medicion(fila: dict, previa: dict | None) -> dict:
    """La medición en forma única de una fila leída; sobre una previa conserva lo que la fila no trae (como el formulario)."""
    plano = {**cf.valores_form(previa), **cf.leido_a_valores(fila)} if previa else cf.leido_a_valores(fila)
    plano["origen"] = cf.origen_de(fila.get("origen"), "csv")
    return cf.medicion_desde_form(plano, previa)


def bascula_del_archivo(filas: list) -> str | None:
    """La báscula del archivo: la única etiqueta que traen sus filas (None si ninguna o si hay varias distintas)."""
    unicas = {}
    for fila in filas:
        e = basculas.etiqueta(fila.get("bascula")) if isinstance(fila, dict) else None
        if e:
            unicas.setdefault("".join(e.split()).casefold(), e)
    return next(iter(unicas.values())) if len(unicas) == 1 else None


def preparar(filas, guardadas: list[dict], bascula_lote=None) -> dict:
    """{filas: [{med|None, fecha, hora, bascula, peso_kg, pgc, mme_kg, estado, motivo}], lote: [med], nuevas, reemplazan [fechas],
    falta_bascula, sugerencias}. Una fila sin báscula usa la del archivo; si no hay, la de la medición que reemplaza y, al
    final, `bascula_lote` (la escrita para todo el lote); `falta_bascula` = aún queda alguna sin ella.
    Filas sin peso, grasa y músculo, sin fecha válida o de una fecha guardada con mejor origen (csv > foto > manual), se omiten; dos del mismo día: queda la de hora más tardía."""
    previas = {m["fecha"]: m for m in guardadas}
    out, candidatas = [], {}
    filas = filas if isinstance(filas, list) else []
    extra_rows = max(0, len(filas) - MAX_FILAS)
    filas = filas[:MAX_FILAS]
    del_archivo, del_lote = bascula_del_archivo(filas), basculas.etiqueta(bascula_lote)
    for i, fila in enumerate(filas):
        info = {"med": None, "fecha": str(fila.get("fecha", "")) if isinstance(fila, dict) else "", "hora": "", "estado": OMITE,
                "motivo": "faltan", "bascula": "", "peso_kg": None, "pgc": None, "mme_kg": None}
        out.append(info)
        if not isinstance(fila, dict):
            continue
        if del_archivo and not basculas.etiqueta(fila.get("bascula")):
            fila = {**fila, "bascula": del_archivo}
        info.update(hora=str(fila.get("hora") or ""), bascula=basculas.etiqueta(fila.get("bascula")) or "",
                    **{k: fila.get(k) for k in cf.OBLIGATORIOS})
        if not fila_valida(fila):
            continue
        try:
            date.fromisoformat(info["fecha"])
            med = _medicion(fila, previas.get(info["fecha"]))
        except (ValueError, ErrorT):
            info["motivo"] = "invalida"
            continue
        previa = previas.get(med["fecha"])
        if previa and cf.rango_origen(cf.origen_de(previa.get("origen"))) > cf.rango_origen(med["origen"]):
            info["motivo"] = "mejor_origen"   # lo guardado vino de una fuente más precisa: no se pisa
            continue
        info["med"] = med
        prev = candidatas.get(med["fecha"])
        if prev is None or (med.get("hora", ""), i) >= (prev[1]["med"].get("hora", ""), prev[0]):
            if prev is not None:
                prev[1].update(med=None, estado=OMITE, motivo="mismo_dia")
            candidatas[med["fecha"]] = (i, info)
        else:
            info.update(med=None, estado=OMITE, motivo="mismo_dia")
    lote, reemplazan = [], []
    for _i, info in sorted(candidatas.values(), key=lambda p: (p[1]["fecha"], p[1]["hora"])):
        info["estado"] = REEMPLAZA if info["fecha"] in previas else NUEVA
        info["motivo"] = ""
        if del_lote and not info["med"].get("bascula"):
            info["med"]["bascula"] = del_lote
        info["bascula"] = info["med"].get("bascula") or ""
        lote.append(info["med"])
        if info["estado"] == REEMPLAZA:
            reemplazan.append(info["fecha"])
    return {"filas": sorted(out, key=lambda x: (x["fecha"], x["hora"])), "lote": lote, "reemplazan": reemplazan,
            "nuevas": len(lote) - len(reemplazan), "omitidas": len(out) - len(lote), "sobran": extra_rows, "falta_bascula": any(not m.get("bascula") for m in lote),
            "sugerencias": cf.sugerencias(guardadas), "dias_repetidos": any(x["motivo"] == "mismo_dia" for x in out)}


def firmar(secret: str, atleta_id: int, filas) -> tuple[str, str]:
    """(payload JSON compacto, firma HMAC): el formulario de confirmar los manda y `verificar` los revisa."""
    payload = json.dumps(filas[:MAX_FILAS], separators=(",", ":"), sort_keys=True)
    return payload, _firma(secret, atleta_id, payload)


def _firma(secret: str, atleta_id: int, payload: str) -> str:
    return hmac.new(secret.encode(), f"inbody-lote:{atleta_id}:{payload}".encode(), hashlib.sha256).hexdigest()


def verificar(secret: str, atleta_id: int, payload, firma) -> list | None:
    """Las filas si la firma es la de este payload y este atleta; None si fue alterado."""
    if not isinstance(payload, str) or not isinstance(firma, str) or not hmac.compare_digest(_firma(secret, atleta_id, payload), firma):
        return None
    try:
        filas = json.loads(payload)
    except ValueError:
        return None
    return filas if isinstance(filas, list) else None


def fusionar(guardadas: list[dict], lote: list[dict]) -> list[dict]:
    fechas = {m["fecha"] for m in lote}
    todas = [m for m in guardadas if m["fecha"] not in fechas]
    for med in sorted(lote, key=lambda m: m["fecha"]):
        todas = cf.agregar(todas, med)   # una gemela guardada (día y año cruzados) se junta con la nueva
    return todas
