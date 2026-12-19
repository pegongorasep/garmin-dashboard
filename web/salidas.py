"""Salidas con GPS de la app nativa (N4): validar el envío, guardarlo como actividad a mano (`origen="app"`) y ocultar duplicados
con Garmin. Sin rutas (están en `app_nativa.py`). La ruta (puntos) vive en `rutas_salida` y nunca sale de la base más que para su dueña."""
import uuid
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import sqlalchemy as sa
from sqlalchemy import select
from sqlalchemy.orm import Session

from dashboard.metricas import salida as mt_salida

from . import hora
from .modelos import ActividadManual, ActivityHeartRate, RutaSalida
from .sources import dedupe

MAX_PUNTOS = 50_000
MAX_PAUSAS = 1_000
MAX_BYTES = 2 * 1024 * 1024
MAX_DURACION_S = 24 * 3600
TIPOS = ("caminar", "correr")


class Invalida(ValueError):
    pass


def _instante(texto) -> datetime:
    """ISO 8601 con zona (o «Z») a UTC naive."""
    if not isinstance(texto, str):
        raise Invalida("fecha")
    try:
        d = datetime.fromisoformat(texto.strip().replace("Z", "+00:00"))
    except ValueError:
        raise Invalida("fecha") from None
    if d.tzinfo is None:
        raise Invalida("fecha")
    return d.astimezone(timezone.utc).replace(tzinfo=None)


def validar(d: dict, ahora_utc: datetime) -> dict:
    """Los datos del envío ya revisados: {id, inicio, fin, zona, pausas (ms), puntos}; lanza `Invalida`."""
    try:
        sid = str(uuid.UUID(str(d.get("id", ""))))
    except ValueError:
        raise Invalida("id") from None
    inicio, fin = _instante(d.get("inicio")), _instante(d.get("fin"))
    if inicio.year < 2000 or fin <= inicio or (fin - inicio).total_seconds() > MAX_DURACION_S or inicio > ahora_utc + timedelta(days=1):
        raise Invalida("fecha")
    zona = d.get("zona")
    try:
        ZoneInfo(zona)
    except Exception:   # noqa: BLE001 - zona inexistente, vacía o de otro tipo
        raise Invalida("zona") from None
    puntos = d.get("puntos")
    if not isinstance(puntos, list) or not puntos or len(puntos) > MAX_PUNTOS:
        raise Invalida("puntos")
    pausas = []
    crudas = d.get("pausas") or []
    if not isinstance(crudas, list) or len(crudas) > MAX_PAUSAS:
        raise Invalida("pausas")
    for p in crudas:
        if not isinstance(p, list) or len(p) != 2:
            raise Invalida("pausas")
        a, b = _instante(p[0]), _instante(p[1])
        if b > a:
            pausas.append([(a - inicio).total_seconds() * 1000, (b - inicio).total_seconds() * 1000])
    return {"id": sid, "inicio": inicio, "fin": fin, "zona": zona, "pausas": pausas, "puntos": puntos}


def de_salida(db: Session, usuario_id: int, salida_id: str) -> ActividadManual | None:
    return db.scalar(select(ActividadManual).where(ActividadManual.salida_id == salida_id, ActividadManual.usuario_id == usuario_id))


def respuesta(db: Session, fila: ActividadManual) -> dict:
    """Lo que se le responde a la app (el resumen guardado, con el tipo actual)."""
    r = db.scalar(select(RutaSalida).where(RutaSalida.actividad_id == fila.id))
    base = dict((r.resumen if r else None) or {})
    return {"distancia_m": base.get("distancia_m", fila.distancia_m or 0), "duracion_s": base.get("duracion_s", fila.duracion_s),
            "movimiento_s": fila.duracion_s, "ritmo_s_km": base.get("ritmo_s_km"), "tipo": fila.tipo, "actividad_id": fila.id}


def guardar(db: Session, usuario_id: int, v: dict) -> ActividadManual:
    """Calcula y guarda la salida (sin commit de avisos; sí hace commit). Lanza `Invalida("vacia")` si no hubo movimiento."""
    total_s = (v["fin"] - v["inicio"]).total_seconds()
    r = mt_salida.analizar(v["puntos"], v["pausas"], total_s)
    if r["distancia_m"] <= 0 or r["movimiento_s"] <= 0:
        raise Invalida("vacia")
    fila = ActividadManual(usuario_id=usuario_id, fecha=hora.local(v["inicio"], v["zona"]).date(), tipo=r["tipo"],
                           distancia_m=r["distancia_m"], duracion_s=r["movimiento_s"], origen="app", salida_id=v["id"],
                           inicio=v["inicio"], fin=v["fin"], zona=v["zona"])
    db.add(fila)
    db.flush()
    resumen = {k: r[k] for k in ("distancia_m", "duracion_s", "ritmo_s_km")} | {"zona": v["zona"]}
    db.add(RutaSalida(actividad_id=fila.id, puntos=v["puntos"], resumen=resumen))
    db.commit()
    dedupe.hide_duplicates(db, usuario_id)
    return fila


def borrar_ruta(db: Session, actividad_id: int) -> None:
    db.execute(sa.delete(RutaSalida).where(RutaSalida.actividad_id == actividad_id))
    db.execute(sa.delete(ActivityHeartRate).where(ActivityHeartRate.actividad_id == actividad_id))   # phone-source samples (web/sources)


def borrar_rutas_de(db: Session, usuario_id: int) -> None:
    """Todas las rutas de una persona (al borrar o reiniciar su cuenta)."""
    ids = select(ActividadManual.id).where(ActividadManual.usuario_id == usuario_id)
    db.execute(sa.delete(RutaSalida).where(RutaSalida.actividad_id.in_(ids)))
    db.execute(sa.delete(ActivityHeartRate).where(ActivityHeartRate.actividad_id.in_(ids)))
