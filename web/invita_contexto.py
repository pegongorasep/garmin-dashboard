"""Who invites, for the signed-out pages of a group invitation: first name of the inviter and the group name, nothing else."""
import re

from . import auth
from .modelos import Grupo, InvitacionGrupo, Usuario, ahora

LIGA = re.compile(r"/grupos/unirse/([\w-]{8,120})")


def primer_nombre(u: Usuario | None) -> str:
    palabras = ((u.nombre or "") if u else "").split()
    return palabras[0] if palabras else ""


def de_cookie(db, valor: str) -> dict | None:
    """`{"quien", "grupo"}` for the invitation link kept in the return cookie, or None (no link, expired, unknown)."""
    m = LIGA.fullmatch(valor or "")
    if m is None:
        return None
    inv = db.get(InvitacionGrupo, auth.hash_token(m.group(1)))
    if inv is None or inv.expira <= ahora():
        return None
    grupo = db.get(Grupo, inv.grupo_id)
    if grupo is None:
        return None
    return {"quien": primer_nombre(db.get(Usuario, inv.creada_por)) if inv.creada_por else "", "grupo": grupo.nombre}
