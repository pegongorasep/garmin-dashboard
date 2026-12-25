"""F7b: panel de admin (/admin). Solo el admin; a los demás un 404. No muestra datos de entrenamiento de nadie."""
import re
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from plan import motor_v6
from plan import simulador
from . import auth, conexion, formatos, hora, permisos, sincronizar, sync_web, tubo, uso, viajes_en_orden
from .atleta import crudo_de
from .deps import actual, formulario, get_db, render, settings as get_settings
from .modelos import Grupo, Invitacion, Sincronizacion, Subida, Usuario, ahora

DIAS_ATRASADO = 2


def es_admin(usuario: Usuario | None, settings) -> bool:
    if usuario is None or usuario.borrado is not None:
        return False
    return bool(usuario.es_admin) or bool(settings.admin_correo and
                                          auth.normalizar_correo(usuario.correo) == auth.normalizar_correo(settings.admin_correo))


def ve_diseno(usuario: Usuario | None, settings) -> bool:
    """Quién abre /diseno: el admin, y quien tenga el permiso que él da en el panel."""
    if usuario is None or usuario.borrado is not None:
        return False
    return es_admin(usuario, settings) or bool(usuario.ve_diseno)


def diseno_de(db: Session, settings) -> dict:
    """La tarjeta del permiso: quién lo tiene y a quién se le puede dar (el admin no aparece, lo ve siempre)."""
    otros = [u for u in db.scalars(select(Usuario).where(Usuario.borrado.is_(None)).order_by(Usuario.correo))
             if not es_admin(u, settings)]
    return {"con": [{"id": u.id, "correo": u.correo} for u in otros if u.ve_diseno],
            "sin": [(str(u.id), u.correo) for u in otros if not u.ve_diseno]}


def viajes_de(db: Session, settings) -> dict:
    """The «Viajes en orden (prueba)» card: who has the switch on, and who can be given it (people and groups)."""
    personas = [u for u in db.scalars(select(Usuario).where(Usuario.borrado.is_(None)).order_by(Usuario.correo))]
    grupos = list(db.scalars(select(Grupo).order_by(Grupo.nombre, Grupo.id)))
    return {"con": [{"tipo": "persona", "id": u.id, "nombre": u.correo} for u in personas if u.viajes_en_orden]
                   + [{"tipo": "grupo", "id": g.id, "nombre": g.nombre} for g in grupos if g.viajes_en_orden],
            "personas": [(str(u.id), u.correo) for u in personas if not u.viajes_en_orden],
            "grupos": [(str(g.id), g.nombre) for g in grupos if not g.viajes_en_orden]}


def usuarios_de(db: Session, admin: Usuario) -> list[dict]:
    """Solo las columnas del panel: correo, apodo, repo, última subida, versión del motor, atrasado (y si es de prueba)."""
    subidas = db.scalars(select(Subida).where(Subida.ok.is_(True)).order_by(Subida.fecha.desc(), Subida.id.desc())).all()
    ultima: dict[int, Subida] = {}
    for s in subidas:
        ultima.setdefault(s.usuario_id, s)
    actual = subidas[0].motor if subidas else None   # la versión "vigente" es la de la subida más reciente de todos
    sincs: dict[int, Sincronizacion] = {}
    for x in db.scalars(select(Sincronizacion).order_by(Sincronizacion.id.desc())):
        sincs.setdefault(x.usuario_id, x)
    hoy = ahora().date()
    limite = ahora() - timedelta(days=DIAS_ATRASADO)
    filas = []
    for u in db.scalars(select(Usuario).where(Usuario.borrado.is_(None)).order_by(Usuario.id)):
        s = ultima.get(u.id)
        atrasado = s is not None and (s.fecha < limite or (actual is not None and s.motor != actual))
        filas.append({"id": u.id, "correo": u.correo, "apodo": u.apodo, "repo": u.repo,
                      "ultima_subida": s.fecha.strftime("%Y-%m-%d %H:%M") if s else None,
                      "motor": s.motor if s else None, "atrasado": atrasado,
                      "prueba": auth.es_correo_prueba(u.correo) and not u.es_admin,
                      "sinc": sinc_de(sincs.get(u.id)), "meses": sincronizar.meses(u, hoy), "puede_sinc": conexion._gh_listo(u),
                      "liga": f"/a/{u.id}/ajustes" if permisos.puede_ver(db, admin, u.id) and u.id != admin.id else None})
    return filas


def sinc_de(s: Sincronizacion | None) -> dict | None:
    """Cómo va la última sincronización de alguien (también las programadas): solo estado, error y fecha; nada de sus datos."""
    if s is None:
        return None
    viva = s.estado in sincronizar.VIVAS
    error = (s.error if s.error in sync_web.ACCIONES else "otra") if s.estado == "error" else None
    cuando = s.actualizada if viva else (s.terminada or s.actualizada)
    return {"estado": "viva" if viva else s.estado, "error": error, "fecha": cuando.strftime("%Y-%m-%d %H:%M") if cuando else ""}


USADAS_A_LA_VISTA = 10


def invitaciones_de(db: Session) -> list[dict]:
    """Pendientes (sin usar y vigentes); el token en claro no se guarda, solo se ve al crearla."""
    pend = db.scalars(select(Invitacion).where(Invitacion.usada_en.is_(None), Invitacion.expira > ahora())
                      .order_by(Invitacion.creada.desc())).all()
    return [{"id": i.token_hash, "nota": i.nota, "creada": i.creada.strftime("%Y-%m-%d"),
             "expira": i.expira.strftime("%Y-%m-%d")} for i in pend]


def usadas_de(db: Session) -> list[dict]:
    """Las últimas invitaciones ya usadas y con qué cuenta (correo y Google entran por la misma invitación)."""
    filas = db.execute(select(Invitacion, Usuario.correo).outerjoin(Usuario, Usuario.id == Invitacion.usada_por)
                       .where(Invitacion.usada_en.is_not(None))
                       .order_by(Invitacion.usada_en.desc()).limit(USADAS_A_LA_VISTA)).all()
    return [{"nota": i.nota, "correo": correo or "—", "fecha": i.usada_en.strftime("%Y-%m-%d")} for i, correo in filas]


def revocar_invitacion(db: Session, token_hash: str) -> bool:
    inv = db.get(Invitacion, token_hash)
    if inv is None or inv.usada_en is not None:
        return False
    db.delete(inv)
    db.commit()
    return True


def datos_simulador() -> dict:
    """Todo lo que pinta /admin/simulador: resultados, matriz y umbrales (motor v6). Personas 100 % sintéticas."""
    resultados = simulador.simular_todas()
    for r in resultados:
        r["tope_max"] = max([w["min"] for w in r["semanas"]] + [1])
        r["fallan_claves"] = [x for x in r["reglas"] if x["ok"] is False]
    return {"resultados": resultados, "claves": simulador.CLAVES,
            "textos_reglas": {x["clave"]: x["texto"] for x in resultados[0]["reglas"]} if resultados else {},
            "umbrales": simulador.UMBRALES, "umbrales_motor": motor_v6.UMBRALES}

router = APIRouter()


def admin_de(usuario, settings) -> Usuario:
    if not es_admin(usuario, settings):
        raise HTTPException(404)
    return usuario

def pagina(request, db, admin, **extra):
    return render(request, "admin.html", atleta=admin, pref="", invitaciones=invitaciones_de(db), usadas=usadas_de(db),
                  usuarios=usuarios_de(db, admin), diseno=diseno_de(db, request.app.state.settings), viajes=viajes_de(db, request.app.state.settings),
                  dias=DIAS_ATRASADO, formatos=formatos.lista(db), **extra)


@router.get("/admin")
def panel(request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    return pagina(request, db, admin_de(usuario, settings))


@router.get("/admin/simulador")
def simulador_pagina(request: Request, usuario=Depends(actual), settings=Depends(get_settings)):
    admin = admin_de(usuario, settings)
    return render(request, "simulador.html", atleta=admin, pref="", **datos_simulador())


@router.get("/admin/uso")
def uso_pagina(request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    """Cuánto y cómo se usa la app (docs/PLAN_USO.md): solo contadores por persona anónima («Persona N», «tú» el admin); sin correos ni nombres."""
    admin = admin_de(usuario, settings)
    hoy = hora.hoy_de(request.app.state.reloj, crudo_de(db, admin))
    return render(request, "admin_uso.html", atleta=admin, pref="", r=uso.resumen(db, hoy, uso.dias_de(request.query_params.get("dias")), admin.id),
                  tube=tubo.usage(db, request.app.state.reloj()))


@router.post("/admin/invitar")
def invitar(request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    admin = admin_de(usuario, settings)
    nota = str(form.get("nota", "")).strip()[:200] or None
    token = auth.crear_invitacion(db, admin.id, nota)
    # sin redirigir: el token en claro solo existe en esta respuesta
    return pagina(request, db, admin, liga_nueva=f"{settings.base_url}/invitacion/{token}")


@router.post("/admin/revocar")
def revocar(request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    admin = admin_de(usuario, settings)
    ok = revocar_invitacion(db, str(form.get("id", "")))
    return pagina(request, db, admin, mensaje=request.state.t("admin.revocada" if ok else "admin.no_pendiente"))


@router.post("/admin/diseno")
def permiso_diseno(request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    """Da (`acceso=1`) o quita (`acceso=0`) el permiso de ver el sistema de diseño."""
    admin = admin_de(usuario, settings)
    ident, acceso = str(form.get("id", "")), str(form.get("acceso", ""))
    persona = db.get(Usuario, int(ident)) if re.fullmatch(r"[0-9]{1,9}", ident) else None
    if persona is None or persona.borrado is not None or es_admin(persona, settings) or acceso not in ("0", "1"):
        raise HTTPException(404)
    persona.ve_diseno = acceso == "1"
    db.commit()
    clave = "admin.diseno_dado" if persona.ve_diseno else "admin.diseno_quitado"
    return pagina(request, db, admin, diseno_mensaje=request.state.t(clave, correo=persona.correo))


@router.post("/admin/viajes-en-orden")
def interruptor_viajes_en_orden(request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    """Turns the «Viajes en orden (prueba)» switch on (`acceso=1`) or off (`acceso=0`) for a person or a group (`tipo`)."""
    admin = admin_de(usuario, settings)
    tipo, ident, acceso = str(form.get("tipo", "")), str(form.get("id", "")), str(form.get("acceso", ""))
    if tipo not in ("persona", "grupo") or acceso not in ("0", "1") or not re.fullmatch(r"[0-9]{1,9}", ident):
        raise HTTPException(404)
    fila = viajes_en_orden.poner(db, tipo, int(ident), acceso == "1")
    if fila is None:
        raise HTTPException(404)
    nombre = fila.correo if tipo == "persona" else fila.nombre
    clave = "admin.viajes_dado" if acceso == "1" else "admin.viajes_quitado"
    return pagina(request, db, admin, viajes_mensaje=request.state.t(clave, nombre=nombre))


def _persona(db: Session, ident: int, settings) -> Usuario:
    persona = db.get(Usuario, ident)
    if persona is None or persona.borrado is not None:
        raise HTTPException(404)
    return persona


def _para_admin(respuesta):
    """La franja del admin no ofrece los botones de la persona (poner su key, ir a Garmin): solo «Reintentar»."""
    if isinstance(respuesta, dict) and respuesta.get("sinc") and (respuesta["sinc"].get("accion") or {}).get("url"):
        respuesta["sinc"]["accion"] = None
    return respuesta


@router.get("/admin/sync/{ident}")
def sync_estado(ident: int, request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    """La franja de la persona `ident` en el panel: lo mismo que ve ella en /api/sync."""
    admin_de(usuario, settings)
    return _para_admin(sync_web.estado_de(request, db, settings, _persona(db, ident, settings)))


@router.post("/admin/sync/{ident}")
def sync_pedir(ident: int, request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    """El admin pide una sincronización de otra persona: como su botón (el siguiente mes del historial o lo normal), sin el tope por hora."""
    admin_de(usuario, settings)
    persona = _persona(db, ident, settings)
    sin_app = JSONResponse({"error": "sin_app", "texto": request.state.t("admin.sync_sin_app")}, status_code=409)
    return _para_admin(sync_web.pedir_de(request, db, settings, persona, "normal", limite=False, sin_app=sin_app))
