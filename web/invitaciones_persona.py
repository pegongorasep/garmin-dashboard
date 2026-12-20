"""Invitations to a group sent to a person found by search (docs/PLAN_USUARIOS.md U3). Pure logic, no routes (`invitar_persona.py` has them).

Rules (all enforced here, server-side):
- Anyone who is a member can invite (the same people who can create the group's link).
- The invitee is looked up by EXACT @username (what the search returns), so the search rules apply: never by email, live accounts only,
  not blocked in either direction, `.test` accounts and real accounts never see each other, the demo group takes only `.test` accounts.
- Refused outright: unknown / not visible (`no_encontrada`), already a member (`ya_miembro`), group full (`lleno`), 20 invitations in 24 h (`limite`).
- Silent: a pending invitation for the same (group, person), or one declined in the last 30 days, answer exactly like a sent one
  (`enviada`) and create nothing: the inviter is never told that someone said «no, gracias».
- An invitation lasts 30 days; after that it is `vencida` and disappears. Leaving, removal, deleting the group or the account cancel them.
"""
from datetime import timedelta

import sqlalchemy as sa
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import auth, usuario_nombre
from .moderation.hidden import blocked_with
from .modelos import Grupo, InvitacionPersona, MiembroGrupo, Usuario, ahora

DIAS_VIGENCIA = 30
DIAS_SIN_REINVITAR = 30
MAX_POR_DIA = 20


def vencer(db: Session) -> None:
    """Marks as `vencida` every pending invitation past its date. No commit."""
    db.execute(sa.update(InvitacionPersona).where(InvitacionPersona.estado == "pendiente", InvitacionPersona.vence <= ahora())
               .values(estado="vencida", respondida=ahora()))


def cancelar(db: Session, grupo_id: int | None = None, de_id: int | None = None, para_id: int | None = None) -> int:
    """Cancels the pending invitations matching every given filter (group / sender / invitee). No commit. Returns how many."""
    cond = [InvitacionPersona.estado == "pendiente"]
    if grupo_id is not None:
        cond.append(InvitacionPersona.grupo_id == grupo_id)
    if de_id is not None:
        cond.append(InvitacionPersona.de_id == de_id)
    if para_id is not None:
        cond.append(InvitacionPersona.para_id == para_id)
    return db.execute(sa.update(InvitacionPersona).where(*cond).values(estado="cancelada", respondida=ahora())).rowcount


def borrar_de_persona(db: Session, usuario_id: int) -> None:
    """Account deletion: every invitation sent or received goes (history included)."""
    db.execute(sa.delete(InvitacionPersona).where(sa.or_(InvitacionPersona.de_id == usuario_id, InvitacionPersona.para_id == usuario_id)))


def borrar_de_grupo(db: Session, grupo_id: int) -> None:
    """Group deletion: its invitations go (history included, the table has a foreign key to the group)."""
    db.execute(sa.delete(InvitacionPersona).where(InvitacionPersona.grupo_id == grupo_id))


def invitable(db: Session, yo: Usuario, objetivo: Usuario | None) -> bool:
    """Same visibility as the search: a live, named account with a @username, not blocked either way, on the same side of the demo wall."""
    if objetivo is None or objetivo.id == yo.id:
        return False
    if objetivo.borrado is not None or objetivo.fusionada_en is not None or objetivo.suspendido is not None:
        return False
    if not objetivo.usuario or not (objetivo.nombre or "").strip():
        return False
    if auth.es_correo_prueba(objetivo.correo) != auth.es_correo_prueba(yo.correo):
        return False
    return objetivo.id not in blocked_with(db, yo.id)


def enviar(db: Session, yo: Usuario, grupo: Grupo, usuario_texto: str, *, cerrado_a, lleno: bool) -> tuple[str, InvitacionPersona | None]:
    """Tries to invite `@usuario_texto` to `grupo` (the caller already checked that `yo` is a member). Returns (codigo, invitacion):
    `enviada` with a new row, `enviada` with None (silent no-op: duplicate or declined recently), or a refusal code. Commits nothing.
    `cerrado_a(db, persona, grupo)` is the demo-group rule; `lleno` says the group has no room."""
    nombre = usuario_nombre.normalizar(usuario_texto)
    objetivo = db.scalar(select(Usuario).where(Usuario.usuario == nombre)) if usuario_nombre.valido(nombre) else None
    if not invitable(db, yo, objetivo) or cerrado_a(db, objetivo, grupo):
        return "no_encontrada", None
    if db.scalar(select(MiembroGrupo.id).where(MiembroGrupo.grupo_id == grupo.id, MiembroGrupo.usuario_id == objetivo.id)):
        return "ya_miembro", None
    if lleno:
        return "lleno", None
    ahora_ = ahora()
    if db.scalar(select(sa.func.count()).select_from(InvitacionPersona).where(
            InvitacionPersona.de_id == yo.id, InvitacionPersona.creada > ahora_ - timedelta(days=1))) >= MAX_POR_DIA:
        return "limite", None
    vencer(db)
    db.flush()
    previa = db.scalar(select(InvitacionPersona.id).where(
        InvitacionPersona.grupo_id == grupo.id, InvitacionPersona.para_id == objetivo.id,
        sa.or_(InvitacionPersona.estado == "pendiente",
               sa.and_(InvitacionPersona.estado == "rechazada", InvitacionPersona.respondida > ahora_ - timedelta(days=DIAS_SIN_REINVITAR)))).limit(1))
    if previa is not None:
        return "enviada", None   # indistinguishable from a real send: nobody learns about a decline
    inv = InvitacionPersona(grupo_id=grupo.id, de_id=yo.id, para_id=objetivo.id, creada=ahora_, vence=ahora_ + timedelta(days=DIAS_VIGENCIA))
    db.add(inv)
    db.flush()
    return "enviada", inv


def pendientes_de(db: Session, usuario: Usuario) -> list[dict]:
    """What the invitee sees: pending, not expired, from a live non-blocked person to a group that still exists, newest first.
    Marks the expired ones first. Commits only if it expired something."""
    vencer(db)
    ocultos = blocked_with(db, usuario.id)
    filas = db.execute(select(InvitacionPersona, Grupo, Usuario).join(Grupo, Grupo.id == InvitacionPersona.grupo_id)
                       .join(Usuario, Usuario.id == InvitacionPersona.de_id)
                       .where(InvitacionPersona.para_id == usuario.id, InvitacionPersona.estado == "pendiente")
                       .order_by(InvitacionPersona.creada.desc(), InvitacionPersona.id.desc())).all()
    out = []
    for inv, g, de in filas:
        if de.id in ocultos or de.borrado is not None:
            continue
        miembros = db.scalar(select(sa.func.count()).select_from(MiembroGrupo).where(MiembroGrupo.grupo_id == g.id))
        out.append({"id": inv.id, "grupo_id": g.id, "grupo": g.nombre, "de": ((de.nombre or "") + " " + (de.apellido or "")).strip() or de.usuario or "",
                    "miembros": miembros})
    return out


def propia_pendiente(db: Session, usuario: Usuario, inv_id: int) -> InvitacionPersona | None:
    """The invitation if it is pending, not expired and addressed to `usuario` (and the sender is not blocked); else None."""
    vencer(db)
    inv = db.get(InvitacionPersona, inv_id)
    if inv is None or inv.para_id != usuario.id or inv.estado != "pendiente" or inv.de_id in blocked_with(db, usuario.id):
        return None
    return inv


def responder(db: Session, inv: InvitacionPersona, estado: str) -> None:
    inv.estado, inv.respondida = estado, ahora()
