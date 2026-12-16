"""`POST /api/uso`: cuántas veces al día se abre la app (y si es instalada: `app`), a qué pantallas se entra y qué notificaciones se tocan (docs/PLAN_USO.md).

Guarda solo contadores en `uso_diario` (persona, día local, evento, veces): sin hora, IP, navegador ni texto. Lo manda `site/uso.js` con
sendBeacon y `site/sw.js` al tocar una notificación. Solo con sesión, sin CSRF (es un beacon), cuerpo máximo 256 B, tope por persona;
responde 204 siempre y nunca lanza. Las páginas Jinja (Aprende, Ajustes) cuentan su pantalla con `contar_pantalla` desde su ruta.
"""
import json
import re
import threading
import time
from datetime import date, timedelta

import sqlalchemy as sa
from fastapi import APIRouter, Request
from fastapi.responses import Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import auth
from .ajustes_web import crudo_de, hoy_de
from .deps import cuerpo
from .modelos import UsoDiario
from .push import TIPOS

router = APIRouter()
MAX_CUERPO = 256
POR_MINUTO = 60
DIAS_GUARDADO = 90
PANTALLAS = ("hoy", "plan", "progreso", "viaje", "pasaporte", "grupo", "chat", "monito", "aprende", "ajustes")
_TIPOS_PUSH = "|".join(TIPOS + ("prueba",))
_VALIDO = re.compile(rf"abrir|app|p:(?:{'|'.join(PANTALLAS)})|push:(?:{_TIPOS_PUSH})")
_TOPE_PERSONAS = 2000
_candado = threading.Lock()
_ventanas: dict[int, list[float]] = {}   # persona -> instantes (monotónicos) del último minuto
_limpiado: list[date] = []   # el día de la última limpieza de este proceso


def evento_valido(e) -> bool:
    return isinstance(e, str) and _VALIDO.fullmatch(e) is not None


def dentro_del_tope(llave: int, reloj=time.monotonic) -> bool:
    """Cuenta este envío; False si la persona ya mandó `POR_MINUTO` en el último minuto."""
    ahora = reloj()
    with _candado:
        if len(_ventanas) >= _TOPE_PERSONAS and llave not in _ventanas:
            for k in [k for k, v in _ventanas.items() if not v or v[-1] < ahora - 60]:
                del _ventanas[k]
            if len(_ventanas) >= _TOPE_PERSONAS:
                _ventanas.clear()
        v = [t for t in _ventanas.get(llave, ()) if t > ahora - 60]
        if len(v) >= POR_MINUTO:
            _ventanas[llave] = v
            return False
        v.append(ahora)
        _ventanas[llave] = v
        return True


def sumar(db: Session, usuario_id: int, dia: date, evento: str) -> bool:
    """Suma una vez al evento del día (UPDATE ... + 1; si no hay fila, INSERT, y si otro hilo la creó a la vez, UPDATE otra vez). No hace commit.
    Un evento fuera de la lista blanca se ignora (False). Una vez al día por proceso borra lo de más de `DIAS_GUARDADO` días."""
    if not evento_valido(evento):
        return False
    donde = (UsoDiario.usuario_id == usuario_id, UsoDiario.dia == dia, UsoDiario.evento == evento)
    suma = sa.update(UsoDiario).where(*donde).values(veces=UsoDiario.veces + 1)
    if not db.execute(suma).rowcount:
        try:
            with db.begin_nested():
                db.add(UsoDiario(usuario_id=usuario_id, dia=dia, evento=evento, veces=1))
        except IntegrityError:
            db.execute(suma)
    if not _limpiado or _limpiado[0] != dia:
        _limpiado[:] = [dia]
        db.execute(sa.delete(UsoDiario).where(UsoDiario.dia < dia - timedelta(days=DIAS_GUARDADO)))
    return True


def contar_pantalla(request: Request, db: Session, usuario, pantalla: str) -> None:
    """Para las páginas Jinja: cuenta que `usuario` entró a `pantalla`. Si truena, la página sigue igual."""
    try:
        with db.begin_nested():
            sumar(db, usuario.id, hoy_de(request.app.state.reloj, crudo_de(db, usuario)), f"p:{pantalla}")
        db.commit()
    except Exception:   # noqa: BLE001  contar nunca tumba una página
        pass


@router.post("/api/uso", status_code=204)
def uso(request: Request):
    try:
        sesion = request.cookies.get(auth.COOKIE_SESION)
        if not sesion:
            return Response(status_code=204)
        largo = request.headers.get("content-length")
        if largo is not None and largo.isdigit() and int(largo) > MAX_CUERPO:
            return Response(status_code=204)
        crudo = cuerpo(request)
        if len(crudo) > MAX_CUERPO:
            return Response(status_code=204)
        c = json.loads(crudo)
        evento = c.get("e") if isinstance(c, dict) else None
        if not evento_valido(evento):
            return Response(status_code=204)
        db = request.app.state.sesiones()
        try:
            u = auth.usuario_de_sesion(db, sesion)
            if u is not None and dentro_del_tope(u.id):
                sumar(db, u.id, hoy_de(request.app.state.reloj, crudo_de(db, u)), evento)
                db.commit()
        finally:
            db.close()
    except Exception:   # noqa: BLE001  contar nunca tumba nada
        pass
    return Response(status_code=204)
