"""People search (`GET /api/personas/buscar?q=`), the base of «invite to a group by @username or name» (docs/PLAN_USUARIOS.md).

Rules (decided here, once):
- Never by email; the answer never has one.
- Matches the @username by prefix, or the name (first/last name, accent-insensitive, every typed word is the start of a word).
  Someone with `buscable_por_nombre` off is found only when `q` is exactly their @username.
- Never shown: yourself, people blocked in either direction, deleted/merged/suspended accounts, accounts with no name yet, and
  the other side of the demo wall (`.test` accounts only see `.test` accounts and the rest never see them).
- Order: people sharing a group with you, then the exact @username, then the rest (by @username); at most 10.
- Photos only for people who share a group with you (`/perfil/foto` is private to those); others show initials.
The name filter runs in Python over the live accounts that can possibly match (accent folding is not portable SQL).
"""
from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import auth, perfil, usuario_nombre
from .deps import actual, get_db
from .moderation.hidden import blocked_with
from .modelos import InvitacionPersona, MiembroGrupo, Usuario, ahora

router = APIRouter()
MIN_Q = 2
MAX_Q = 40
MAX_RESULTADOS = 10
BUSQUEDAS_POR_MINUTO = 30


def _palabras(u: Usuario) -> list[str]:
    return usuario_nombre.sin_acentos(f"{u.nombre or ''} {u.apellido or ''}").split()


def _coincide(u: Usuario, q: str, palabras_q: list[str]) -> bool:
    if u.usuario == q.replace(" ", ""):
        return True   # the exact @username always finds the person, even with name search off
    if not u.buscable_por_nombre:
        return False
    if u.usuario.startswith(q.replace(" ", "")):
        return True
    suyas = _palabras(u)
    return bool(palabras_q) and all(any(w.startswith(p) for w in suyas) for p in palabras_q)


def buscar(db: Session, yo: Usuario, texto: str, grupo_id: int | None = None) -> list[dict]:
    q = usuario_nombre.normalizar(texto)[:MAX_Q]
    q = " ".join(q.split())
    if len(q.replace(" ", "")) < MIN_Q:
        return []
    mia_prueba = auth.es_correo_prueba(yo.correo)
    vetados = blocked_with(db, yo.id) | {yo.id}
    candidatos = db.scalars(select(Usuario).where(
        Usuario.borrado.is_(None), Usuario.fusionada_en.is_(None), Usuario.suspendido.is_(None),
        Usuario.usuario.is_not(None), Usuario.nombre.is_not(None), Usuario.nombre != "", Usuario.id.not_in(vetados))).all()
    palabras_q = q.split()
    halladas = [u for u in candidatos if auth.es_correo_prueba(u.correo) == mia_prueba and _coincide(u, q, palabras_q)]
    if not halladas:
        return []
    mios = select(MiembroGrupo.grupo_id).where(MiembroGrupo.usuario_id == yo.id)
    ids = [u.id for u in halladas]
    en_comun = set(db.scalars(select(MiembroGrupo.usuario_id).where(MiembroGrupo.usuario_id.in_(ids), MiembroGrupo.grupo_id.in_(mios))).all())
    ya_en_grupo: set[int] = set()
    enviadas: set[int] = set()
    if grupo_id is not None and db.scalar(select(MiembroGrupo.id).where(MiembroGrupo.grupo_id == grupo_id, MiembroGrupo.usuario_id == yo.id)):
        ya_en_grupo = set(db.scalars(select(MiembroGrupo.usuario_id).where(MiembroGrupo.grupo_id == grupo_id, MiembroGrupo.usuario_id.in_(ids))).all())
        enviadas = set(db.scalars(select(InvitacionPersona.para_id).where(
            InvitacionPersona.grupo_id == grupo_id, InvitacionPersona.para_id.in_(ids), InvitacionPersona.estado == "pendiente", InvitacionPersona.vence > ahora())).all())
    exacto = q.replace(" ", "")
    halladas.sort(key=lambda u: (u.id not in en_comun, u.usuario != exacto, u.usuario))
    halladas = halladas[:MAX_RESULTADOS]
    fotos = perfil.urls_foto(db, [u.id for u in halladas if u.id in en_comun])
    out = []
    for u in halladas:
        fila = {"id": u.id, "usuario": u.usuario, "nombre": u.nombre, "apellido": u.apellido, "foto": fotos.get(u.id)}
        if grupo_id is not None:
            fila["miembro"] = u.id in ya_en_grupo
            fila["invitada"] = u.id in enviadas   # «Invitación enviada»: only pending ones; a decline is never shown
        out.append(fila)
    return out


@router.get("/api/personas/buscar")
def api_buscar(request: Request, q: str = "", grupo_id: int | None = None, usuario=Depends(actual), db: Session = Depends(get_db)):
    if usuario is None:
        return JSONResponse({"error": "Entra primero."}, status_code=401)
    limite = request.app.state.__dict__.setdefault("limite_buscar_personas", auth.LimitePorIp(tope=BUSQUEDAS_POR_MINUTO, ventana=60))
    if not limite.permite(f"u{usuario.id}"):
        return JSONResponse({"error": "Demasiadas búsquedas."}, status_code=429)
    return {"personas": buscar(db, usuario, q, grupo_id)}
