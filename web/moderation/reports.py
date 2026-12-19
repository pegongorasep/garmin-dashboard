"""POST /api/reportes: someone reports a chat message or photo, a feed comment or a person.

Only what the reporter can see can be reported (404 otherwise). One report per (reporter, kind, target): repeating it is a no-op.
After reporting, `hidden.hidden_for` hides that content for the reporter (and only for them). Admins get a push and an email that
say only that there is a new report (never the content)."""
import logging
from datetime import timedelta

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from dashboard import i18n

from .. import admin, chat, correo, feed, permisos, push
from ..deps import actual, formulario, get_db, settings as get_settings
from ..modelos import ChatMensaje, Comentario, Reporte, Usuario, ahora

router = APIRouter()
log = logging.getLogger(__name__)

MOTIVOS = ("ofensivo", "spam", "otro")
TIPOS = ("chat_mensaje", "chat_foto", "comentario", "persona")
MAX_NOTA = 500
MAX_POR_HORA = 10   # reports per reporter per hour


def _err(request: Request, clave: str, status: int):
    return JSONResponse({"error": i18n.t(f"mod.err.{clave}", request.state.idioma)}, status_code=status)


def _resolver(db: Session, usuario: Usuario, settings, tipo: str, objetivo: int):
    """(reported_id, group_id) of something the reporter may see, or an error key ("no_encontrado" 404 | "propio" 400)."""
    if tipo in ("chat_mensaje", "chat_foto"):
        m = db.get(ChatMensaje, objetivo)
        if m is None or m.tipo != "persona" or m.borrado or m.autor_id is None or chat._miembro(db, usuario, m.grupo_id) is None:
            return "no_encontrado"
        if tipo == "chat_foto" and not m.foto_clave:
            return "no_encontrado"
        return "propio" if m.autor_id == usuario.id else (m.autor_id, m.grupo_id)
    if tipo == "comentario":
        c = db.get(Comentario, objetivo)
        if c is None or feed._actividad(db, usuario, c.dueno_id, c.clave, settings) is None \
                or not permisos.puede_ver_social(db, usuario, c.autor_id):
            return "no_encontrado"
        return "propio" if c.autor_id == usuario.id else (c.autor_id, None)
    p = db.get(Usuario, objetivo)
    if p is None or p.borrado is not None or not permisos.puede_ver_social(db, usuario, objetivo):
        return "no_encontrado"
    return "propio" if p.id == usuario.id else (p.id, None)


def admins_de(db: Session, settings) -> list[Usuario]:
    return [u for u in db.scalars(select(Usuario).where(Usuario.borrado.is_(None)).order_by(Usuario.id)) if admin.es_admin(u, settings)]


def avisar_admins(db: Session, settings, reporte_id: int, mandar=None) -> None:
    """Push + email to the admin(s): «there is a new report» and the link, never the content. Never raises."""
    try:
        for a in admins_de(db, settings):
            texto = lambda idioma: (i18n.t("mod.aviso_t", idioma), i18n.t("mod.aviso_x", idioma))   # noqa: E731
            push.notificar(db, settings, a, "social", texto, "/admin/reportes", "reportes", clave=f"reporte:{reporte_id}", mandar=mandar)
            idioma = push.idioma_de(a)
            correo.enviar(settings, a.correo, i18n.t("mod.correo_asunto", idioma),
                          i18n.t("mod.correo_texto", idioma, liga=f"{settings.base_url}/admin/reportes"))
    except Exception:   # noqa: BLE001
        log.warning("moderation: no se pudo avisar al admin", exc_info=True)


@router.post("/api/reportes")
def api_reportar(request: Request, form=Depends(formulario), usuario=Depends(actual), db: Session = Depends(get_db),
                 settings=Depends(get_settings)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    tipo, motivo = str(form.get("tipo", "")), str(form.get("motivo", ""))
    nota = str(form.get("nota", "")).strip()
    try:
        objetivo = int(form.get("id", ""))
    except ValueError:
        return _err(request, "no_encontrado", 404)
    if tipo not in TIPOS:
        return _err(request, "no_encontrado", 404)
    if motivo not in MOTIVOS:
        return _err(request, "motivo", 400)
    if len(nota) > MAX_NOTA:
        return _err(request, "nota", 400)
    quien = _resolver(db, usuario, settings, tipo, objetivo)
    if isinstance(quien, str):
        return _err(request, quien, 404 if quien == "no_encontrado" else 400)
    previo = db.scalar(select(Reporte.id).where(Reporte.reportante_id == usuario.id, Reporte.tipo == tipo, Reporte.objetivo_id == objetivo))
    if previo is not None:   # idempotent
        return {"ok": True, "repetido": True}
    recientes = db.scalar(select(sa.func.count()).select_from(Reporte).where(
        Reporte.reportante_id == usuario.id, Reporte.creado > ahora() - timedelta(hours=1)))
    if recientes >= MAX_POR_HORA:
        return _err(request, "tope", 429)
    r = Reporte(reportante_id=usuario.id, tipo=tipo, objetivo_id=objetivo, reportado_id=quien[0], grupo_id=quien[1], motivo=motivo,
                nota=nota or None)
    try:
        db.add(r)
        db.commit()
    except IntegrityError:   # the same report arrived twice at once
        db.rollback()
        return {"ok": True, "repetido": True}
    avisar_admins(db, settings, r.id, request.app.state.mandar_push)
    return {"ok": True, "repetido": False}
