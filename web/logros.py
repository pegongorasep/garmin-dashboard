"""Logros y contadores (Celebraciones C4): semanas completas, planes terminados y carreras. Lógica.

Semanas y planes se guardan en la tabla `logros` (una fila por usuario+tipo+clave) para no perder la cuenta al cambiar de plan; las carreras
se cuentan en vivo de `data["carreras"]` (los datos de Garmin no se borran). Todo sale del `data.json` ya calculado:
- Semana completa = todas las sesiones de una semana con plan hechas (una semana en pausa o sin sesiones no cuenta). La clave es el lunes:
  una semana repetida que se completa de nuevo es otra semana. Una semana ya pasada no se borra nunca; la actual (o futura) se quita si
  deja de estar completa.
- Plan terminado = `celebraciones.plan_logrado` (la misma regla que la celebración de Hoy): la última semana está completa o ya pasó y se hizo 2/3 o más.
- Hacia atrás se recuperan las semanas del plan actual y las carreras reconocibles del historial.
`registrar` es idempotente y no tumba al que llama; solo lo corre la propia persona (no un coach ni el grupo).
"""
import logging
from datetime import date

import sqlalchemy as sa
from sqlalchemy import select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session

from dashboard.celebraciones import plan_logrado

from .modelos import Logro, ahora

log = logging.getLogger("web.logros")

def completos(data: dict) -> tuple[dict, dict]:
    """({lunes: detalle}, {inicio del plan: detalle}) de lo que `data` ya muestra como logrado. Puro."""
    semanas, plan_sem = {}, []
    for s in data.get("semanas_hoy") or []:
        p = s.get("plan")
        if not p or s.get("antes_plan") or (p.get("total") or 0) <= 0:
            continue
        plan_sem.append(s)
        if p["hechas"] >= p["total"]:
            semanas[s["inicio"]] = {"sesiones": p["total"], "minutos": round((s.get("stats") or {}).get("minutos") or 0)}
    logrado = plan_logrado(plan_sem, (data.get("plan") or {}).get("inicio"))
    planes = {str(data["plan"]["inicio"]): logrado[0]} if logrado else {}
    return semanas, planes


def _insertar(db: Session, filas: list[dict]) -> None:
    """INSERT ... ON CONFLICT DO NOTHING: dos peticiones a la vez no chocan con la clave única."""
    if not filas:
        return
    insert = {"postgresql": postgresql.insert, "sqlite": sqlite.insert}[db.get_bind().dialect.name]
    db.execute(insert(Logro).on_conflict_do_nothing(index_elements=["usuario_id", "tipo", "clave"]), filas)


def registrar(db: Session, uid: int, data: dict) -> dict | None:
    """Agrega los logros que falten y quita la semana en curso si dejó de estar completa. Lee antes: sin cambios no escribe ni hace
    commit. Un fallo solo se registra en el log (y devuelve None). Devuelve los conteos que quedan, {"semana": n, "plan": n}, para que
    `resumen` no vuelva a contarlos."""
    try:
        semanas, planes = completos(data)
        hoy = date.fromisoformat((data.get("generado") or "")[:10])
        tabla = Logro.__table__
        existentes = {(t, c) for t, c in db.execute(select(Logro.tipo, Logro.clave).where(Logro.usuario_id == uid))}
        # La semana en curso o futura que ya no está completa se quita; las pasadas no se tocan nunca.
        vigentes = [s["inicio"] for s in data.get("semanas_hoy") or [] if s.get("estado") != "pasada"]
        sobran = [c for c in vigentes if ("semana", c) in existentes and c not in semanas]
        base = {"usuario_id": uid, "creado": ahora()}
        filas = [{**base, "tipo": "semana", "clave": c, "fecha": date.fromisoformat(c), "detalle": d} for c, d in semanas.items()]
        filas += [{**base, "tipo": "plan", "clave": c, "fecha": hoy, "detalle": d} for c, d in planes.items()]
        filas = [f for f in filas if (f["tipo"], f["clave"]) not in existentes]
        conteo = {"semana": sum(1 for t, c in existentes if t == "semana" and c not in sobran),
                  "plan": sum(1 for t, _ in existentes if t == "plan")}
        for f in filas:
            conteo[f["tipo"]] += 1
        if not sobran and not filas:
            return conteo   # nada que agregar ni quitar: ni escribe ni hace commit
        if sobran:
            db.execute(sa.delete(tabla).where(tabla.c.usuario_id == uid, tabla.c.tipo == "semana", tabla.c.clave.in_(sobran)))
        _insertar(db, filas)
        db.commit()
        return conteo
    except Exception:
        log.exception("logros: no se pudo registrar para el usuario %s", uid)
        db.rollback()
        return None


def resumen(db: Session, uid: int, data: dict, semanas: bool = True, carreras: bool = True, conteo: dict | None = None) -> dict:
    """{"semanas", "planes", "carreras"} (enteros). Con `semanas=False` (no comparte el plan) salen sin semanas ni planes; con
    `carreras=False` (no comparte actividades), sin carreras. `conteo`: lo que devolvió `registrar` (evita la consulta)."""
    cuenta = conteo if conteo is not None else dict(db.execute(select(Logro.tipo, sa.func.count()).where(Logro.usuario_id == uid).group_by(Logro.tipo)).all())
    return {"semanas": cuenta.get("semana", 0) if semanas else None, "planes": cuenta.get("plan", 0) if semanas else None,
            "carreras": len(data.get("carreras") or []) if carreras else None}
