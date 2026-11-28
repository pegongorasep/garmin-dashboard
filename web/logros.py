"""Logros y contadores (Celebraciones C4): semanas completas, planes terminados y carreras. Lógica.

Semanas y planes se guardan en la tabla `logros` (una fila por usuario+tipo+clave) para no perder la cuenta al cambiar de plan; las carreras
se cuentan en vivo de `data["carreras"]` (los datos de Garmin no se borran). Todo sale del `data.json` ya calculado:
- Semana completa = todas las sesiones de una semana con plan hechas (una semana en pausa o sin sesiones no cuenta). La clave es el lunes:
  una semana repetida que se completa de nuevo es otra semana. Una semana ya pasada no se borra nunca; la actual (o futura) se quita si
  deja de estar completa.
- Plan terminado = la última semana del plan está completa o ya pasó, y se hicieron 2/3 o más de las sesiones del plan.
- Hacia atrás se recuperan las semanas del plan actual y las carreras reconocibles del historial.
`registrar` es idempotente y no tumba al que llama; solo lo corre la propia persona (no un coach ni el grupo).
"""
import logging
from datetime import date

import sqlalchemy as sa
from sqlalchemy import select
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Session

from .modelos import Logro, ahora

log = logging.getLogger("web.logros")

FRACCION_PLAN = 2 / 3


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
    planes = {}
    inicio = (data.get("plan") or {}).get("inicio")
    if inicio and plan_sem:
        ultima = max(plan_sem, key=lambda s: s["inicio"])
        hechas, total = sum(s["plan"]["hechas"] for s in plan_sem), sum(s["plan"]["total"] for s in plan_sem)
        terminado = ultima["estado"] == "pasada" or ultima["inicio"] in semanas
        if terminado and hechas >= FRACCION_PLAN * total:
            planes[str(inicio)] = {"semanas": len(plan_sem), "hechas": hechas, "total": total}
    return semanas, planes


def _insertar(db: Session, filas: list[dict]) -> None:
    """INSERT ... ON CONFLICT DO NOTHING: dos peticiones a la vez no chocan con la clave única."""
    if not filas:
        return
    insert = {"postgresql": postgresql.insert, "sqlite": sqlite.insert}[db.get_bind().dialect.name]
    db.execute(insert(Logro).on_conflict_do_nothing(index_elements=["usuario_id", "tipo", "clave"]), filas)


def registrar(db: Session, uid: int, data: dict) -> None:
    """Agrega los logros que falten y quita la semana en curso si dejó de estar completa. Hace commit; un fallo solo se registra en el log."""
    try:
        semanas, planes = completos(data)
        hoy = date.fromisoformat((data.get("generado") or "")[:10])
        tabla = Logro.__table__
        propios = sa.and_(tabla.c.usuario_id == uid, tabla.c.tipo == "semana")
        # La semana en curso o futura que ya no está completa se quita; las pasadas no se tocan nunca.
        vigentes = [s["inicio"] for s in data.get("semanas_hoy") or [] if s.get("estado") != "pasada"]
        db.execute(sa.delete(tabla).where(propios, tabla.c.clave.in_(vigentes), tabla.c.clave.not_in(list(semanas))))
        base = {"usuario_id": uid, "creado": ahora()}
        filas = [{**base, "tipo": "semana", "clave": c, "fecha": date.fromisoformat(c), "detalle": d} for c, d in semanas.items()]
        filas += [{**base, "tipo": "plan", "clave": c, "fecha": hoy, "detalle": d} for c, d in planes.items()]
        _insertar(db, filas)
        db.commit()
    except Exception:
        log.exception("logros: no se pudo registrar para el usuario %s", uid)
        db.rollback()


def resumen(db: Session, uid: int, data: dict, semanas: bool = True, carreras: bool = True) -> dict:
    """{"semanas", "planes", "carreras"} (enteros). Con `semanas=False` (no comparte el plan) salen sin semanas ni planes; con
    `carreras=False` (no comparte actividades), sin carreras."""
    cuenta = dict(db.execute(select(Logro.tipo, sa.func.count()).where(Logro.usuario_id == uid).group_by(Logro.tipo)).all())
    return {"semanas": cuenta.get("semana", 0) if semanas else None, "planes": cuenta.get("plan", 0) if semanas else None,
            "carreras": len(data.get("carreras") or []) if carreras else None}
