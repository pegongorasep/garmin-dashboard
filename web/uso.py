"""`POST /api/uso`: cuántas veces al día se abre la app (y si es instalada: `app`), a qué pantallas se entra y qué notificaciones se tocan (docs/PLAN_USO.md).

Guarda solo contadores en `uso_diario` (persona, día local, evento, veces): sin hora, IP, navegador ni texto. Lo manda `site/uso.js` con
sendBeacon y `site/sw.js` al tocar una notificación. Solo con sesión, sin CSRF (es un beacon), cuerpo máximo 256 B, tope por persona;
responde 204 siempre y nunca lanza. Las páginas Jinja (Aprende, Ajustes) cuentan su pantalla con `contar_pantalla` desde su ruta.
"""
import json
import re
import threading
import time
from datetime import date, datetime, timedelta

import sqlalchemy as sa
from fastapi import APIRouter, Request
from fastapi.responses import Response
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .atleta import crudo_de
from . import auth, hora
from .deps import cuerpo
from .modelos import (ActividadManual, ChatMensaje, DatoGarmin, Invitacion, InvitacionPersona, Logro, MiembroGrupo, NotificacionApagada, NotificacionEnviada, Plan,
                      Subida, SuscripcionPush, Sincronizacion, UsoDiario, Usuario, Viaje)
from .push import TIPOS
from .viaje_km import CORRER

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
            sumar(db, usuario.id, hora.hoy_de(request.app.state.reloj, crudo_de(db, usuario)), f"p:{pantalla}")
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
                sumar(db, u.id, hora.hoy_de(request.app.state.reloj, crudo_de(db, u)), evento)
                db.commit()
        finally:
            db.close()
    except Exception:   # noqa: BLE001  contar nunca tumba nada
        pass
    return Response(status_code=204)


# --- U2: lo que muestra /admin/uso (solo cuentas del admin; nada de correos ni nombres) ---

DIAS_VISTA = (7, 30, 90)
CLAVES_ENVIADAS = {"invitacion_grupo": "invitacion:", "chat": "chat:", "coach": "coach:", "corrida": "corrida:", "semana": "semana:", "domingo": "domingo:"}   # `grupo`: dos prefijos; `social`: las respuestas a comentarios no guardan clave
DIAS_SIN_SINCRONIZAR = 3
SEMANAS_ALTA = 8


def dias_de(valor) -> int:
    """`?dias=`: solo 7, 30 o 90; cualquier otra cosa, 30."""
    return int(valor) if isinstance(valor, str) and valor in ("7", "30", "90") else 30


def _pct(n, total) -> int:
    return round(100 * n / total) if total else 0


def _lunes(d: date) -> date:
    return d - timedelta(days=d.weekday())


def _rango_garmin(db, desde: date):
    """{usuario_id: (corridas en total, corridas desde `desde`)} de Garmin: una sola consulta."""
    c = DatoGarmin.contenido
    inicio = c["startTimeLocal"].as_string()
    nuevas = sa.func.sum(sa.case((inicio >= desde.isoformat(), 1), else_=0))
    filas = db.execute(sa.select(DatoGarmin.usuario_id, sa.func.count(), nuevas).where(
        DatoGarmin.tipo == "actividad", c[("activityType", "typeKey")].as_string().in_(CORRER)).group_by(DatoGarmin.usuario_id)).all()
    return {u: (n, int(v or 0)) for u, n, v in filas}


def resumen(db: Session, hoy: date, dias: int, admin_id: int | None = None) -> dict:
    """Todo lo de `/admin/uso` con consultas agregadas (GROUP BY), no una por persona. Las cuentas de prueba (`.test`) y las borradas no cuentan.
    `hoy` es la fecha local del admin; `dias` ya viene validado (`dias_de`). Lo que de verdad no se sabe sale como None («—»)."""
    dias = dias if dias in DIAS_VISTA else 30
    desde = hoy - timedelta(days=dias - 1)
    desde_dt = datetime.combine(desde, datetime.min.time())
    personas = {u.id: u for u in db.scalars(sa.select(Usuario).where(Usuario.borrado.is_(None)))
                if not u.correo.lower().partition("@")[2].endswith(".test")}
    ids = set(personas)
    etiqueta = {i: ("tú" if i == admin_id else f"Persona {i}") for i in ids}

    # abrir por persona y día (90 días): activas, barras y retención
    abrir: dict[int, dict[date, int]] = {}
    for uid, dia, n in db.execute(sa.select(UsoDiario.usuario_id, UsoDiario.dia, sa.func.sum(UsoDiario.veces)).where(
            UsoDiario.evento == "abrir", UsoDiario.dia >= hoy - timedelta(days=DIAS_GUARDADO - 1)).group_by(UsoDiario.usuario_id, UsoDiario.dia)):
        if uid in ids:
            abrir.setdefault(uid, {})[dia] = int(n)
    primer_dato = min((d for v in abrir.values() for d in v), default=None)

    def activas(dias_: int) -> set[int]:
        lim = hoy - timedelta(days=dias_ - 1)
        return {u for u, v in abrir.items() if any(lim <= d <= hoy for d in v)}
    act7, act30, act_hoy = activas(7), activas(30), {u for u, v in abrir.items() if hoy in v}
    aper_hoy = sum(v.get(hoy, 0) for v in abrir.values())
    aper7 = sum(n for v in abrir.values() for d, n in v.items() if hoy - timedelta(days=6) <= d <= hoy)
    cifras = {"hoy": len(act_hoy), "d7": len(act7), "d30": len(act30), "cuentas": len(ids), "aperturas_hoy": aper_hoy,
              "promedio7": round(aper7 / len(act7), 1) if act7 else None}

    # barras por día (la ventana elegida)
    barras = []
    for k in range(dias):
        d = hoy - timedelta(days=k)
        n = sum(1 for v in abrir.values() if d in v)
        barras.append({"dia": d.isoformat(), "personas": n, "aperturas": sum(v.get(d, 0) for v in abrir.values())})
    tope = max((b["personas"] for b in barras), default=0)
    for b in barras:
        b["pct"] = _pct(b["personas"], tope)

    # eventos de la ventana por persona y evento
    por_evento: dict[int, dict[str, tuple[int, int]]] = {}
    for uid, ev, n, dd in db.execute(sa.select(UsoDiario.usuario_id, UsoDiario.evento, sa.func.sum(UsoDiario.veces), sa.func.count(sa.distinct(UsoDiario.dia))).where(
            UsoDiario.dia >= desde).group_by(UsoDiario.usuario_id, UsoDiario.evento)):
        if uid in ids:
            por_evento.setdefault(uid, {})[ev] = (int(n), int(dd))

    # pantallas (7 días)
    pantallas = [{"pantalla": ev[2:], "personas": int(p), "veces": int(n)} for ev, n, p in db.execute(
        sa.select(UsoDiario.evento, sa.func.sum(UsoDiario.veces), sa.func.count(sa.distinct(UsoDiario.usuario_id))).where(
            UsoDiario.evento.like("p:%"), UsoDiario.dia >= hoy - timedelta(days=6)).group_by(UsoDiario.evento))]
    pantallas.sort(key=lambda x: (-x["veces"], x["pantalla"]))
    topep = max((p["veces"] for p in pantallas), default=0)
    for p in pantallas:
        p["pct"] = _pct(p["veces"], topep)

    # notificaciones: enviadas (el tipo se deduce del prefijo de la clave) y tocadas
    caso = sa.case(*[(NotificacionEnviada.clave.like(pre + "%"), tipo) for tipo, pre in CLAVES_ENVIADAS.items()],
                   (NotificacionEnviada.clave.like("grupo:%") | NotificacionEnviada.clave.like("grupoact:%"), "grupo"), else_="otro")
    enviadas = {t: int(n) for t, n in db.execute(sa.select(caso, sa.func.count()).where(NotificacionEnviada.fecha >= desde_dt).group_by(caso))}
    tocadas = {t: 0 for t in push_tipos()}
    for v in por_evento.values():
        for ev, (n, _) in v.items():
            if ev.startswith("push:"):
                tocadas[ev[5:]] = tocadas.get(ev[5:], 0) + n
    notificaciones = [{"tipo": t, "enviadas": None if t in ("social", "prueba") else enviadas.get(t, 0), "tocadas": n} for t, n in tocadas.items()]

    # group invitations by search per day (UTC): sent and accepted, anonymous counts of live non-test accounts
    invitaciones: dict[date, list[int]] = {}
    for col, filtro, i in ((InvitacionPersona.creada, InvitacionPersona.creada >= desde_dt, 0),
                           (InvitacionPersona.respondida, sa.and_(InvitacionPersona.respondida >= desde_dt, InvitacionPersona.estado == "aceptada"), 1)):
        for dia, n in db.execute(sa.select(sa.func.date(col), sa.func.count()).where(filtro, InvitacionPersona.de_id.in_(ids)).group_by(sa.func.date(col))):
            invitaciones.setdefault(date.fromisoformat(str(dia)), [0, 0])[i] = int(n)
    invitaciones_dia = [{"dia": d.isoformat(), "enviadas": v[0], "aceptadas": v[1]} for d, v in sorted(invitaciones.items(), reverse=True)]

    # por persona
    ultimo_dia = {u: max(d for d in v if d >= desde) for u, v in abrir.items() if any(d >= desde for d in v)}
    chat = {u: int(n) for u, n in db.execute(sa.select(ChatMensaje.autor_id, sa.func.count()).where(
        ChatMensaje.tipo == "persona", ChatMensaje.borrado.is_(False), ChatMensaje.creado >= desde_dt).group_by(ChatMensaje.autor_id))}
    semanas_ok = {u: int(n) for u, n in db.execute(sa.select(Logro.usuario_id, sa.func.count()).where(
        Logro.tipo == "semana", Logro.fecha >= desde).group_by(Logro.usuario_id))}
    garmin = _rango_garmin(db, desde)
    manual_total = {u: (int(n), int(v or 0)) for u, n, v in db.execute(sa.select(
        ActividadManual.usuario_id, sa.func.count(), sa.func.sum(sa.case((ActividadManual.fecha >= desde, 1), else_=0))).where(
        ActividadManual.tipo == "correr").group_by(ActividadManual.usuario_id))}
    manual_cualquiera = {u for (u,) in db.execute(sa.select(ActividadManual.usuario_id).distinct())}
    subida = {u: f for u, f in db.execute(sa.select(Subida.usuario_id, sa.func.max(Subida.fecha)).where(Subida.ok.is_(True)).group_by(Subida.usuario_id))}
    for u, f in db.execute(sa.select(Sincronizacion.usuario_id, sa.func.max(Sincronizacion.terminada)).where(
            Sincronizacion.estado == "ok").group_by(Sincronizacion.usuario_id)):
        if f and (u not in subida or f > subida[u]):
            subida[u] = f
    conectados = {i for i, u in personas.items() if u.gh_instalacion and u.repo}
    filas = []
    activas_ventana = {u for u, v in abrir.items() if any(d >= desde for d in v)}
    for uid in sorted(activas_ventana):
        ev = por_evento.get(uid, {})
        d_act = len([d for d in abrir[uid] if d >= desde])
        aper = ev.get("abrir", (0, 0))[0]
        pant = sorted(((e[2:], v[0]) for e, v in ev.items() if e.startswith("p:")), key=lambda x: (-x[1], x[0]))
        sinc = subida.get(uid)
        filas.append({"id": uid, "nombre": etiqueta[uid], "dias_activos": d_act, "aperturas": aper, "por_dia": round(aper / d_act, 1) if d_act else None,
                      "ultimo": ultimo_dia[uid].isoformat(), "pantallas": pant,
                      "tocadas": sum(v[0] for e, v in ev.items() if e.startswith("push:")),
                      "sinc": sinc.date().isoformat() if sinc else None, "a_mano": uid not in conectados,
                      "chat": chat.get(uid, 0), "semanas": semanas_ok.get(uid, 0)})
    filas.sort(key=lambda f: (-f["dias_activos"], -f["aperturas"], f["id"]))
    sin_entrar = len(ids - activas_ventana)

    # retención por semana de alta: de las cuentas creadas esa semana, cuántas entraron la semana N después de su alta
    retencion = []
    for k in range(SEMANAS_ALTA):
        lunes = _lunes(hoy) - timedelta(weeks=k)
        grupo = [u for u in personas.values() if _lunes(u.creado.date()) == lunes]
        celdas = {}
        for n in (1, 2, 4):
            elegibles = hechas = 0
            for u in grupo:
                a = u.creado.date() + timedelta(days=7 * n)
                if primer_dato is None or a < primer_dato or a + timedelta(days=6) > hoy:
                    continue   # sin datos de uso en esa semana (antes de U1) o aún no ocurre
                elegibles += 1
                hechas += any(a <= d <= a + timedelta(days=6) for d in abrir.get(u.id, {}))
            celdas[n] = {"entran": hechas, "de": elegibles} if elegibles else None
        retencion.append({"lunes": lunes.isoformat(), "creadas": len(grupo), "celdas": celdas})

    # embudo de arranque (todas las cuentas)
    inv_total = db.scalar(sa.select(sa.func.count()).select_from(Invitacion)) or 0
    inv_usadas = db.scalar(sa.select(sa.func.count()).select_from(Invitacion).where(Invitacion.usada_en.is_not(None))) or 0
    con_plan = {u for (u,) in db.execute(sa.select(Plan.usuario_id))} & ids
    corrieron = {u for u, (n, _) in garmin.items() if n} | {u for u, (n, _) in manual_total.items() if n}
    embudo = [("invitacion", inv_usadas, inv_total), ("cuenta", len(ids), inv_usadas), ("datos", len(conectados | (manual_cualquiera & ids)), len(ids)),
              ("plan", len(con_plan), len(ids)), ("corrida", len(corrieron & ids), len(ids)), ("entro", len(act7), len(ids))]
    embudo = [{"paso": p, "n": n, "de": de, "pct": _pct(n, de)} for p, n, de in embudo]

    # ¿les sirve? (la ventana)
    semanas_v = max(dias / 7, 1)
    c_garmin = sum(v[1] for u, v in garmin.items() if u in ids)
    c_mano = sum(v[1] for u, v in manual_total.items() if u in ids)
    en_viaje = {u for (u,) in db.execute(sa.select(Viaje.usuario_id).where(Viaje.usuario_id.is_not(None), Viaje.ruta.is_not(None)))} & ids
    en_viaje_grupo = {u for (u,) in db.execute(sa.select(MiembroGrupo.usuario_id).join(Viaje, Viaje.grupo_id == MiembroGrupo.grupo_id).where(Viaje.ruta.is_not(None)))} & ids
    sirve = {"semanas_completas": sum(semanas_ok.get(u, 0) for u in ids), "personas_con_semana": len([u for u in ids if semanas_ok.get(u)]),
             "corridas_garmin": round(c_garmin / semanas_v, 1), "corridas_mano": round(c_mano / semanas_v, 1),
             "viaje": len(en_viaje), "viaje_grupo": len(en_viaje_grupo), "cuentas": len(ids)}

    # salud
    limite = datetime.combine(hoy - timedelta(days=DIAS_SIN_SINCRONIZAR), datetime.min.time())
    atrasadas = len([u for u in conectados if u not in subida or subida[u] < limite])
    suscritas = {u for (u,) in db.execute(sa.select(SuscripcionPush.usuario_id).distinct())} & ids
    apagadas: dict[str, int] = {}
    for u, t in db.execute(sa.select(NotificacionApagada.usuario_id, NotificacionApagada.tipo)):
        if u in ids:
            apagadas[t] = apagadas.get(t, 0) + 1
    salud = {"conectados": len(conectados), "atrasadas": atrasadas, "suscritas": len(suscritas),
             "cuenta_apagada": len([u for u in personas.values() if u.notificaciones is False]),
             "apagadas": sorted(apagadas.items()), "instalada": len([u for u in activas_ventana if "app" in por_evento.get(u, {})]), "abren": len(activas_ventana),
             "en": len([u for u in personas.values() if u.idioma == "en"]), "es": len([u for u in personas.values() if u.idioma == "es"]),
             "sin_idioma": len([u for u in personas.values() if u.idioma not in ("es", "en")])}
    return {"dias": dias, "hoy": hoy.isoformat(), "cifras": cifras, "barras": barras, "pantallas": pantallas, "notificaciones": notificaciones, "invitaciones": invitaciones_dia, "filas": filas,
            "sin_entrar": sin_entrar, "retencion": retencion, "embudo": embudo, "sirve": sirve, "salud": salud}


def push_tipos() -> tuple:
    return TIPOS + ("prueba",)
