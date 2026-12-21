"""People search (`GET /api/personas/buscar?q=`), the base of «invite to a group by @username or name» (docs/PLAN_USUARIOS.md).

Rules (decided here, once):
- Never by email; the answer never has one.
- Minimum 3 letters/digits typed. Separators (. _ - and spaces) are ignored in both the query and the @username.
- Matches the @username when the query is a substring of it, or (query of 5+ chars) is within one typo of it or of its
  prefix of about the query's length; or the name (first/last name, accent-insensitive): every typed word starts a name word,
  or (typed word of 5+ chars) is within one typo of a name word or its same-length prefix.
  Someone with `buscable_por_nombre` off is found only when `q` equals their @username after separator normalization.
- Never shown: yourself, people blocked in either direction, deleted/merged/suspended accounts, accounts with no name yet, and
  the other side of the demo wall (`.test` accounts only see `.test` accounts and the rest never see them).
- Order: people sharing a group with you, then the exact @username, then substring/prefix/name matches, then typo-only matches (each by @username); at most 10.
- Photos only for people who share a group with you (`/perfil/foto` is private to those); others show initials.
The name filter runs in Python over the live accounts that can possibly match (accent folding is not portable SQL).
"""
import re

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import auth, perfil, usuario_nombre
from .deps import actual, get_db
from .moderation.hidden import blocked_with
from .modelos import InvitacionPersona, MiembroGrupo, Usuario, ahora

router = APIRouter()
MIN_Q = 3
TYPO_MIN = 5   # shortest query that gets 1-typo tolerance
MAX_Q = 40
MAX_RESULTADOS = 10
BUSQUEDAS_POR_MINUTO = 30


def _palabras(u: Usuario) -> list[str]:
    return usuario_nombre.sin_acentos(f"{u.nombre or ''} {u.apellido or ''}").split()


def _plano(texto: str) -> str:
    """Query/username without separators («leandro.peniche» / «leandro peniche» -> leandropeniche)."""
    return re.sub(r"[._\-\s]", "", texto)


def _a_un_error(a: str, b: str) -> bool:
    """True when the edit distance (insert, delete, substitute, adjacent swap) is at most 1."""
    if abs(len(a) - len(b)) > 1:
        return False
    i = 0
    while i < min(len(a), len(b)) and a[i] == b[i]:
        i += 1
    if a == b:
        return True
    ra, rb = a[i:], b[i:]
    if len(ra) == len(rb):
        return ra[1:] == rb[1:] or (len(ra) > 1 and ra[0] == rb[1] and ra[1] == rb[0] and ra[2:] == rb[2:])
    corto, largo = (ra, rb) if len(ra) < len(rb) else (rb, ra)
    return largo[1:] == corto


def _cerca(q: str, destino: str) -> bool:
    """One typo from `destino` or from its prefix of the query's length (-1, 0, +1)."""
    return len(q) >= TYPO_MIN and any(_a_un_error(q, destino[:len(q) + d]) for d in (-1, 0, 1))


def _rango(u: Usuario, q: str, palabras_q: list[str]) -> int | None:
    """0 exact @username, 1 substring/name match, 2 typo-only, None no match."""
    plano, usuario = _plano(q), _plano(u.usuario)
    if usuario == plano:
        return 0   # the exact @username always finds the person, even with name search off
    if not u.buscable_por_nombre:
        return None
    suyas = _palabras(u)
    if plano in usuario or (palabras_q and all(any(w.startswith(p) for w in suyas) for p in palabras_q)):
        return 1
    if _cerca(plano, usuario):
        return 2
    if palabras_q and all(any(w.startswith(p) or _cerca(p, w) for w in suyas) for p in palabras_q):
        return 2
    return None


def buscar(db: Session, yo: Usuario, texto: str, grupo_id: int | None = None) -> list[dict]:
    q = usuario_nombre.normalizar(texto)[:MAX_Q]
    q = " ".join(q.split())
    if len(_plano(q)) < MIN_Q:
        return []
    mia_prueba = auth.es_correo_prueba(yo.correo)
    vetados = blocked_with(db, yo.id) | {yo.id}
    candidatos = db.scalars(select(Usuario).where(
        Usuario.borrado.is_(None), Usuario.fusionada_en.is_(None), Usuario.suspendido.is_(None),
        Usuario.usuario.is_not(None), Usuario.nombre.is_not(None), Usuario.nombre != "", Usuario.id.not_in(vetados))).all()
    palabras_q = q.split()
    rangos = {u.id: r for u in candidatos if auth.es_correo_prueba(u.correo) == mia_prueba and (r := _rango(u, q, palabras_q)) is not None}
    halladas = [u for u in candidatos if u.id in rangos]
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
    halladas.sort(key=lambda u: (u.id not in en_comun, rangos[u.id], u.usuario))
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
