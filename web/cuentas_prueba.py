"""Cuentas de prueba (`algo@prueba.test`) desde /admin: crear, entrar con una liga, llenar con datos inventados,
reiniciar, «llega una corrida», completar la semana (actual o pasada), disparar un récord, una carrera o el fin del plan, y borrar. Solo el admin, y solo sobre cuentas `.test`: ninguna de estas rutas toca la cuenta
de una persona real (a lo demás, 404). Lo inventado lo arma `datos_prueba`."""
import re

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import admin, ajustes_web, auth, cuenta, datos_prueba
from .deps import actual, formulario, get_db, settings as get_settings
from .modelos import Usuario

DOMINIO = "prueba.test"
RE_NOMBRE = re.compile(r"[a-z0-9][a-z0-9._-]{0,29}")

router = APIRouter()


def de_prueba(db: Session, ident, settings) -> Usuario:
    """La cuenta de prueba con ese id; 404 si no existe, no es `.test` o es de un admin."""
    ident = str(ident or "")
    u = db.get(Usuario, int(ident)) if re.fullmatch(r"[0-9]{1,9}", ident) else None
    if u is None or u.borrado is not None or not auth.es_correo_prueba(u.correo) or admin.es_admin(u, settings):
        raise HTTPException(404)
    return u


def _con_liga(request, db, quien_admin, u: Usuario, settings, **extra):
    # sin redirigir: el token en claro solo existe en esta respuesta
    token = auth.crear_liga(db, u, limitar=False)
    return admin.pagina(request, db, quien_admin, prueba_liga=f"{settings.base_url}/entrar/liga/{token}",
                        prueba_para=u.correo, **extra)


@router.post("/admin/prueba/crear")
async def crear(request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    form = await formulario(request)
    quien = admin.admin_de(usuario, settings)
    nombre = str(form.get("nombre", "")).strip().lower()
    if not RE_NOMBRE.fullmatch(nombre):
        return admin.pagina(request, db, quien, prueba_error=request.state.t("admin.prueba_nombre_malo"))
    correo = f"{nombre}@{DOMINIO}"
    if db.scalar(select(Usuario.id).where(Usuario.correo == correo)) is not None:
        return admin.pagina(request, db, quien, prueba_error=request.state.t("admin.prueba_ya_existe", correo=correo))
    u = Usuario(correo=correo)
    db.add(u)
    db.commit()
    return _con_liga(request, db, quien, u, settings)


@router.post("/admin/prueba/liga")
async def liga(request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    form = await formulario(request)
    quien = admin.admin_de(usuario, settings)
    return _con_liga(request, db, quien, de_prueba(db, form.get("id"), settings), settings)


def _hoy(request: Request, db: Session, u: Usuario):
    return ajustes_web.hoy_de(request.app.state.reloj, ajustes_web.crudo_de(db, u) or {})


@router.post("/admin/prueba/llenar")
async def llenar(request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    form = await formulario(request)
    quien = admin.admin_de(usuario, settings)
    u = de_prueba(db, form.get("id"), settings)
    historial = str(form.get("historial", ""))
    if historial not in datos_prueba.HISTORIALES:
        raise HTTPException(422)
    partes = {p for p in datos_prueba.PARTES if form.get(p)}
    t = request.state.t
    if not partes:
        return admin.pagina(request, db, quien, prueba_error=t("admin.prueba_nada"))
    datos_prueba.llenar(db, u, historial, partes, _hoy(request, db, u), t("perfil.apellido_prueba"))
    return admin.pagina(request, db, quien, prueba_mensaje=t("admin.prueba_llena", correo=u.correo))


@router.post("/admin/prueba/reiniciar")
async def reiniciar(request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    form = await formulario(request)
    quien = admin.admin_de(usuario, settings)
    u = de_prueba(db, form.get("id"), settings)
    datos_prueba.reiniciar(db, u)
    return admin.pagina(request, db, quien, prueba_mensaje=request.state.t("admin.prueba_reiniciada", correo=u.correo))


@router.post("/admin/prueba/corrida")
async def corrida(request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    form = await formulario(request)
    quien = admin.admin_de(usuario, settings)
    u = de_prueba(db, form.get("id"), settings)
    resultado, sesion = datos_prueba.llega_corrida(db, u, _hoy(request, db, u))
    t = request.state.t
    if resultado == "lista":
        return admin.pagina(request, db, quien, prueba_mensaje=t("admin.prueba_corrida_lista", correo=u.correo,
                                                                sesion=sesion["name"], min=sesion["minutes"]))
    return admin.pagina(request, db, quien, prueba_error=t(f"admin.prueba_corrida_{resultado}", correo=u.correo))


async def _completa(request, usuario, db, settings, pasada: bool):
    form = await formulario(request)
    quien = admin.admin_de(usuario, settings)
    u = de_prueba(db, form.get("id"), settings)
    resultado, n = datos_prueba.completa_semana(db, u, _hoy(request, db, u), pasada)
    t = request.state.t
    clave = f"admin.prueba_semana{'_pasada' if pasada else ''}_{resultado}"
    if resultado == "lista":
        return admin.pagina(request, db, quien, prueba_mensaje=t(clave, correo=u.correo, n=n))
    return admin.pagina(request, db, quien, prueba_error=t(clave, correo=u.correo))


@router.post("/admin/prueba/semana")
async def semana(request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    return await _completa(request, usuario, db, settings, False)


@router.post("/admin/prueba/semana_pasada")
async def semana_pasada(request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    return await _completa(request, usuario, db, settings, True)


@router.post("/admin/prueba/inbody")
async def inbody(request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    form = await formulario(request)
    quien = admin.admin_de(usuario, settings)
    u = de_prueba(db, form.get("id"), settings)
    tipo = str(form.get("tipo", ""))
    if tipo not in datos_prueba.TIPOS_INBODY:
        raise HTTPException(422)
    resultado = datos_prueba.nuevo_inbody(db, u, _hoy(request, db, u), tipo)
    t = request.state.t
    if resultado == "lista":
        return admin.pagina(request, db, quien, prueba_mensaje=t("admin.prueba_inbody_lista", correo=u.correo))
    return admin.pagina(request, db, quien, prueba_error=t(f"admin.prueba_inbody_{resultado}", correo=u.correo))


async def _logro(request, usuario, db, settings, nombre: str, hacer):
    """Dispara un logro: `hacer(db, u, hoy)` devuelve "lista" o el motivo del error (clave `admin.prueba_<nombre>_<motivo>`)."""
    form = await formulario(request)
    quien = admin.admin_de(usuario, settings)
    u = de_prueba(db, form.get("id"), settings)
    resultado = hacer(db, u, _hoy(request, db, u))
    t = request.state.t
    if resultado == "lista":
        return admin.pagina(request, db, quien, prueba_mensaje=t(f"admin.prueba_{nombre}_lista", correo=u.correo))
    return admin.pagina(request, db, quien, prueba_error=t(f"admin.prueba_{nombre}_{resultado}", correo=u.correo))


@router.post("/admin/prueba/record")
async def record(request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    return await _logro(request, usuario, db, settings, "record", datos_prueba.nuevo_record)


@router.post("/admin/prueba/carrera")
async def carrera(request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    return await _logro(request, usuario, db, settings, "carrera", datos_prueba.nueva_carrera)


@router.post("/admin/prueba/termina_plan")
async def termina_plan(request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    return await _logro(request, usuario, db, settings, "plan", lambda *a: datos_prueba.termina_plan(*a)[0])


@router.post("/admin/prueba/borrar")
async def borrar(request: Request, usuario=Depends(actual), db: Session = Depends(get_db), settings=Depends(get_settings)):
    form = await formulario(request)
    quien = admin.admin_de(usuario, settings)
    u = de_prueba(db, form.get("id"), settings)
    correo = u.correo
    cuenta.borrar_cuenta(db, u)
    return admin.pagina(request, db, quien, prueba_mensaje=request.state.t("admin.prueba_borrada", correo=correo))
