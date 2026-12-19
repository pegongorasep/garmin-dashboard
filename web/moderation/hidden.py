"""What a person no longer sees: what they reported and everyone they blocked or who blocked them. Decided here, in Python, once;
chat, feed, profiles, groups, mentions and push all ask this module (never their own copy of the rule)."""
from dataclasses import dataclass, field

import sqlalchemy as sa
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..modelos import Bloqueo, Reporte


@dataclass
class Hidden:
    chat: set[int] = field(default_factory=set)       # chat message ids (reported as message or photo)
    comments: set[int] = field(default_factory=set)   # feed comment ids
    people: set[int] = field(default_factory=set)     # reported or blocked people (both directions of a block): nothing of theirs shows up
    blocked: set[int] = field(default_factory=set)    # only the blocks, in both directions (mentions, push)

    def message(self, m) -> bool:
        return m.id in self.chat or (m.autor_id is not None and m.autor_id in self.people)

    def comment(self, c) -> bool:
        return c.id in self.comments or c.autor_id in self.people


def blocked_with(db: Session, user_id: int) -> set[int]:
    """Ids of people this person blocked plus people who blocked them: neither sees the other's content."""
    out: set[int] = set()
    for a, b in db.execute(select(Bloqueo.bloqueador_id, Bloqueo.bloqueado_id).where(sa.or_(Bloqueo.bloqueador_id == user_id, Bloqueo.bloqueado_id == user_id))):
        out.add(b if a == user_id else a)
    return out


def hidden_for(db: Session, user_id: int) -> Hidden:
    out = Hidden()
    for tipo, objetivo in db.execute(select(Reporte.tipo, Reporte.objetivo_id).where(Reporte.reportante_id == user_id)):
        if tipo in ("chat_mensaje", "chat_foto"):
            out.chat.add(objetivo)
        elif tipo == "comentario":
            out.comments.add(objetivo)
        elif tipo == "persona":
            out.people.add(objetivo)
    out.blocked = blocked_with(db, user_id)
    out.people |= out.blocked
    return out
