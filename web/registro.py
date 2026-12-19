"""Registros técnicos del tubo y de la sincronización: un renglón JSON por evento en la salida estándar, que Cloud Run
convierte en `jsonPayload` (Cloud Logging). Los `log.info` no salen en producción (nivel WARNING): por eso el print.

Privacidad por construcción: solo pasan campos de una lista blanca, cada uno con su regla (`fullmatch`, ASCII, acotado);
un campo raro se descarta, una clave desconocida se ignora. Nunca texto libre, correos, repos, tokens ni mensajes de
excepción. El renglón lleva el id de usuario. Nada de aquí lanza ni toca la base.

Consultar:  gcloud logging read 'jsonPayload.tubo.usuario=<id>' --limit 30 --format=json
"""
import json
import re
from datetime import date

PASOS = ("arranca", "prepara", "busca", "encuentra", "detalles", "salud", "sube", "termina")
SEVERIDADES = ("INFO", "WARNING", "ERROR")
MAX_CUENTA = 100000


def _entero(minimo: int, maximo: int):
    return lambda v: isinstance(v, int) and not isinstance(v, bool) and minimo <= v <= maximo


def _patron(rx: str, largo: int):
    comp = re.compile(rx)
    return lambda v: isinstance(v, str) and len(v) <= largo and comp.fullmatch(v) is not None and v.isascii()


def _de(*validos: str):
    return lambda v: isinstance(v, str) and v in validos


def _fecha(v) -> bool:
    try:
        return isinstance(v, str) and len(v) == 10 and v.isascii() and date.fromisoformat(v) is not None
    except ValueError:
        return False


CAMPOS = {   # campo -> regla; un valor que no la cumple se descarta
    "resultado": _de("ok", "error", "cancelado", "garmin_ocupado"),
    "paso": _de(*PASOS),
    "error": _patron(r"[A-Za-z_][A-Za-z0-9_]{0,39}", 40),               # nombre de la clase de la excepción
    "http": _entero(100, 599),
    "ruta": _patron(r"(?:/[A-Za-z0-9_.\-]{1,40}){1,8}", 120),            # camino de Garmin sin consulta, dígitos vueltos N
    "lugar": _patron(r"[A-Za-z0-9_]{1,40}\.py:[0-9]{1,5}", 60),          # archivo.py:línea del motor
    "actividades": _entero(0, MAX_CUENTA), "detalles": _entero(0, MAX_CUENTA), "faltan": _entero(0, MAX_CUENTA), "pendientes": _entero(0, MAX_CUENTA),
    "esperas_429": _entero(0, MAX_CUENTA), "esperas_5xx": _entero(0, MAX_CUENTA),
    "segundos": _entero(0, 86400), "subida_http": _entero(100, 599),
    "subida": _de("subido", "no_vinculado", "fallo"),
    "bloque_hasta": _fecha, "dias": _entero(0, 400), "semanas": _entero(0, 60), "motor": _entero(0, 1000),
    # los de la web
    "tipo": _de("comprobacion", "historial", "normal", "treinta", "programada"),
    "causa": _de("caduco", "sin_app"),
    "problemas": _entero(0, MAX_CUENTA),
    # errores de JS de los teléfonos (`web/errores_js.py`)
    "archivo": _patron(r"otro|[A-Za-z0-9_]{1,40}\.(?:js|css)", 50),
    "linea": _entero(0, 999999), "columna": _entero(0, 999999),
    "pantalla": _de("hoy", "plan", "progreso", "juntos", "monito", "viaje", "aprende", "ayuda", "cuerpo", "otra"),
    "version": _patron(r"v\d{1,4}", 5),
    "mensaje": _patron(r"[A-Za-z0-9_ .,:;'\"()\[\]{}<>=!?/+-]{1,160}", 160),
}
EVENTO = _patron(r"[a-z_]{1,30}", 30)   # `event_name` del token de GitHub Actions


def limpiar(crudo, permitidos=None) -> dict:
    """Solo los campos de la lista blanca (y de `permitidos`, si se da) con valor válido."""
    if not isinstance(crudo, dict):
        return {}
    return {k: v for k, v in crudo.items() if k in CAMPOS and (permitidos is None or k in permitidos) and CAMPOS[k](v)}


def renglon(severity: str, mensaje: str, usuario, campos: dict | None = None, claims: dict | None = None) -> None:
    """Escribe UN renglón JSON. `mensaje` lo pone el código (nunca texto de fuera). Nunca lanza."""
    try:
        tubo = {"usuario": usuario if isinstance(usuario, int) and not isinstance(usuario, bool) else None}
        if claims:
            run_id, evento = claims.get("run_id"), claims.get("event_name")
            try:
                if run_id is not None:
                    tubo["run_id"] = int(run_id)
            except (TypeError, ValueError):
                pass
            if EVENTO(evento):
                tubo["evento"] = evento
        tubo.update(limpiar(campos))
        print(json.dumps({"severity": severity if severity in SEVERIDADES else "INFO", "message": mensaje, "tubo": tubo},
                         separators=(",", ":")), flush=True)
    except Exception:   # noqa: BLE001  anotar nunca tumba nada
        pass


def del_tubo(usuario, claims: dict, crudo) -> None:
    """El registro que manda el workflow al terminar (`POST /api/tubo/registro`)."""
    campos = limpiar(crudo)
    resultado = campos.get("resultado")
    renglon("ERROR" if resultado == "error" else "INFO", f"tubo: corrida {resultado or 'sin resultado'}", usuario, campos, claims)
